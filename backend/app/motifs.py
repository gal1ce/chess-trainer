"""Tactical motif detection with python-chess only. Every function returns structured facts (pieces, squares,
moves) that are true on the given board; nothing here guesses.

Conventions: `side` is the colour whose pieces are the victims unless stated otherwise. Squares are names ('e5').
"""
import chess

from .chesscore import NAME, VALUE

SLIDERS = (chess.BISHOP, chess.ROOK, chess.QUEEN)


def sq(s: int) -> str:
    return chess.square_name(s)


def pdesc(board: chess.Board, s: int) -> dict:
    p = board.piece_at(s)
    return {"piece": NAME[p.piece_type], "square": sq(s), "color": "White" if p.color else "Black"}


def _safe(board: chess.Board, s: int, color: bool, value: int) -> bool:
    """Would a piece of `value` standing on s be safe? Not attacked, or attacked only by pieces worth at least as
    much while defended (a simple exchange rule, enough for 'trapped' and 'hanging')."""
    att = board.attackers(not color, s)
    if not att:
        return True
    lowest = min(VALUE[board.piece_type_at(a)] if board.piece_type_at(a) != chess.KING else 100 for a in att)
    defended = bool(board.attackers(color, s))
    if lowest < value:
        return False
    return defended


def attacked_pieces(board: chess.Board, by: chess.Square) -> list[int]:
    """Enemy pieces (incl. king) attacked by the piece on `by`."""
    p = board.piece_at(by)
    if not p:
        return []
    return [s for s in board.attacks(by) if board.piece_at(s) and board.piece_at(s).color != p.color]


def fork(board: chess.Board, by: chess.Square) -> dict | None:
    """The piece on `by` attacks two or more valuable enemy pieces (king counts) that it could profitably take."""
    p = board.piece_at(by)
    if not p:
        return None
    targets = []
    for s in attacked_pieces(board, by):
        t = board.piece_at(s)
        if t.piece_type == chess.KING:
            targets.append(s)
        elif VALUE[t.piece_type] > VALUE[p.piece_type] or (VALUE[t.piece_type] >= 3 and not board.attackers(t.color, s)):
            targets.append(s)
    if len(targets) >= 2:
        return {"type": "fork", "by": pdesc(board, by), "targets": [pdesc(board, s) for s in targets]}
    return None


def pins(board: chess.Board, color: bool) -> list[dict]:
    """Pins against `color`: absolute (to the king) and relative (to a more valuable piece behind)."""
    out = []
    for s, p in board.piece_map().items():
        if p.color != color or p.piece_type in (chess.KING, chess.PAWN):
            continue
        if board.is_pinned(color, s):
            pinner = None
            ksq = board.king(color)
            for a in board.attackers(not color, s):
                if board.piece_type_at(a) in SLIDERS and ksq is not None and chess.BB_RAYS[a][ksq] & chess.BB_SQUARES[s]:
                    pinner = a
            if pinner is not None:
                out.append({"type": "pin", "absolute": True, "pinned": pdesc(board, s), "by": pdesc(board, pinner),
                            "behind": pdesc(board, ksq)})
            continue
        for a in board.attackers(not color, s):
            if board.piece_type_at(a) not in SLIDERS:
                continue
            behind = _behind(board, a, s)
            if behind is not None and board.color_at(behind) == color and \
                    board.piece_type_at(behind) != chess.KING and \
                    VALUE[board.piece_type_at(behind)] > VALUE[p.piece_type] and \
                    VALUE[board.piece_type_at(behind)] > VALUE[board.piece_type_at(a)]:
                out.append({"type": "pin", "absolute": False, "pinned": pdesc(board, s), "by": pdesc(board, a),
                            "behind": pdesc(board, behind)})
    return out


def _behind(board: chess.Board, frm: int, through: int) -> int | None:
    """First piece behind `through` on the line from `frm`."""
    ray = chess.BB_RAYS[frm][through]
    if not ray:
        return None
    df = chess.square_file(through) - chess.square_file(frm)
    dr = chess.square_rank(through) - chess.square_rank(frm)
    step_f = (df > 0) - (df < 0)
    step_r = (dr > 0) - (dr < 0)
    f, r = chess.square_file(through) + step_f, chess.square_rank(through) + step_r
    while 0 <= f < 8 and 0 <= r < 8:
        s = chess.square(f, r)
        if board.piece_at(s):
            return s
        f += step_f
        r += step_r
    return None


def skewer(board: chess.Board, by: chess.Square) -> dict | None:
    """A slider on `by` attacks a valuable piece (or the king) with a less valuable, capturable piece behind it."""
    p = board.piece_at(by)
    if not p or p.piece_type not in SLIDERS:
        return None
    for s in attacked_pieces(board, by):
        front = board.piece_at(s)
        back = _behind(board, by, s)
        if back is None or board.color_at(back) == p.color:
            continue
        bp = board.piece_at(back)
        fv = 100 if front.piece_type == chess.KING else VALUE[front.piece_type]
        if fv > VALUE[bp.piece_type] and VALUE[bp.piece_type] >= 3:
            return {"type": "skewer", "by": pdesc(board, by), "front": pdesc(board, s), "behind": pdesc(board, back)}
    return None


def discovered(before: chess.Board, move: chess.Move) -> dict | None:
    """Moving a piece uncovers an attack by a friendly slider on an enemy piece (or a check)."""
    me = before.turn
    after = before.copy(stack=False)
    after.push(move)
    for s, p in after.piece_map().items():
        if p.color != me or p.piece_type not in SLIDERS or s == move.to_square:
            continue
        new = set(after.attacks(s)) - set(before.attacks(s))
        for t in new:
            tp = after.piece_at(t)
            if tp and tp.color != me and (tp.piece_type == chess.KING or VALUE[tp.piece_type] >= 3):
                return {"type": "discovered_attack", "moved": pdesc(after, move.to_square), "by": pdesc(after, s),
                        "target": pdesc(after, t)}
    return None


def trapped(board: chess.Board, color: bool) -> list[dict]:
    """Pieces of `color` (minor or better) that are attacked and have no safe square to go to."""
    out = []
    for s, p in board.piece_map().items():
        if p.color != color or p.piece_type in (chess.KING, chess.PAWN):
            continue
        v = VALUE[p.piece_type]
        if _safe(board, s, color, v):
            continue
        b = board.copy(stack=False)
        if b.turn != color:
            b.push(chess.Move.null()) if not b.is_check() else None
        if b.turn != color:
            continue
        escapes = []
        for m in b.legal_moves:
            if m.from_square != s:
                continue
            target = b.piece_at(m.to_square)
            if target and VALUE[target.piece_type] >= v:      # can trade itself for equal or more
                escapes.append(m)
                continue
            b2 = b.copy(stack=False)
            b2.push(m)
            if _safe(b2, m.to_square, color, v):
                escapes.append(m)
        if not escapes:
            out.append({"type": "trapped", "piece": pdesc(board, s),
                        "attackers": [pdesc(board, a) for a in board.attackers(not color, s)]})
    return out


def back_rank_mate(board: chess.Board) -> bool:
    """Checkmate where the king stands on its first rank, boxed in by its own pieces."""
    if not board.is_checkmate():
        return False
    color = board.turn
    k = board.king(color)
    home = 0 if color == chess.WHITE else 7
    if chess.square_rank(k) != home:
        return False
    fwd = 1 if color == chess.WHITE else -1
    blockers = [chess.square(f, home + fwd) for f in range(max(0, chess.square_file(k) - 1), min(8, chess.square_file(k) + 2))]
    return all(board.color_at(b) == color for b in blockers)


def walk_line(board: chess.Board, sans: list[str]) -> list[dict]:
    """Play a line and record per ply: the move, what it captured, checks, material balance (for the side that
    started the line), and the motifs that appear right after it."""
    start = board.turn
    b = board.copy(stack=False)
    out = []
    from .chesscore import material_balance
    base = material_balance(b, start)
    for i, san in enumerate(sans):
        try:
            m = b.parse_san(san)
        except ValueError:
            break
        captured = b.piece_at(m.to_square) if not b.is_en_passant(m) else chess.Piece(chess.PAWN, not b.turn)
        mover = b.turn
        disc = discovered(b, m)
        b.push(m)
        step = {"ply": i, "san": san, "by": "White" if mover else "Black",
                "piece": NAME[b.piece_type_at(m.to_square)], "to": sq(m.to_square),
                "captures": {"piece": NAME[captured.piece_type], "square": sq(m.to_square)} if captured else None,
                "check": b.is_check(), "mate": b.is_checkmate(), "stalemate": b.is_stalemate(),
                "material": material_balance(b, start) - base, "motifs": []}
        f = fork(b, m.to_square)
        if f:
            step["motifs"].append(f)
        sk = skewer(b, m.to_square)
        if sk:
            step["motifs"].append(sk)
        if disc:
            step["motifs"].append(disc)
        if b.is_checkmate() and back_rank_mate(b):
            step["motifs"].append({"type": "back_rank_mate"})
        for t in trapped(b, b.turn):
            step["motifs"].append(t)
        for p in pins(b, b.turn):
            if p["by"]["square"] == sq(m.to_square):
                step["motifs"].append(p)
        out.append(step)
    return out


def defenders_removed(before: chess.Board, move: chess.Move) -> list[dict]:
    """Own pieces that the moving piece defended before the move and that are now undefended and attacked."""
    me = before.turn
    after = before.copy(stack=False)
    after.push(move)
    out = []
    for s in before.attacks(move.from_square):
        p = before.piece_at(s)
        if not p or p.color != me or p.piece_type == chess.KING or s == move.to_square:
            continue
        if after.attackers(not me, s) and not after.attackers(me, s):
            out.append(pdesc(after, s))
    return out


def squares_given_up(before: chess.Board, move: chess.Move, reply_to: int | None) -> bool:
    """True when the moved piece used to cover the square the opponent's reply lands on."""
    if reply_to is None:
        return False
    after = before.copy(stack=False)
    after.push(move)
    return reply_to in before.attacks(move.from_square) and reply_to not in after.attacks(move.to_square)


def new_attacks(before: chess.Board, after: chess.Board, attacker: bool) -> list[dict]:
    """Pieces of the other side that `attacker` attacks in `after` but not in `before` (what a move changed)."""
    def attacked(b):
        res = set()
        for s, p in b.piece_map().items():
            if p.color != attacker and p.piece_type != chess.PAWN and b.attackers(attacker, s):
                res.add(s)
        return res
    return [pdesc(after, s) for s in sorted(attacked(after) - attacked(before)) if after.piece_at(s)]


CONCRETE_MOTIFS = ("fork", "skewer", "discovered_attack", "trapped", "back_rank_mate")


def concrete(board: chess.Board, sans: list[str]) -> bool:
    """Is this line a threat a player would name? A capture, a check, a mate, a fork/skewer/discovered attack/trapped
    piece, or a line that wins at least two pawns' worth once the defender has replied. A plain developing move
    (a free tempo is often worth 15% in the win% formula) is not."""
    steps = walk_line(board, sans[:6])
    if not steps:
        return False
    s0 = steps[0]
    if s0["captures"] or s0["check"] or any(s["mate"] for s in steps):
        return True
    if any(m["type"] in CONCRETE_MOTIFS for m in s0["motifs"]):
        return True
    settled = [s for s in steps if s["ply"] % 2 == 1]
    return bool(settled) and settled[-1]["material"] >= 2
