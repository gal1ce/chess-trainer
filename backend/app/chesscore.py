"""Pure chess helpers shared by analysis, facts and puzzle generation."""
import math

import chess

VALUE = {chess.PAWN: 1, chess.KNIGHT: 3, chess.BISHOP: 3, chess.ROOK: 5, chess.QUEEN: 9, chess.KING: 0}
NAME = {chess.PAWN: "pawn", chess.KNIGHT: "knight", chess.BISHOP: "bishop", chess.ROOK: "rook",
        chess.QUEEN: "queen", chess.KING: "king"}

# class thresholds in win% lost (SPEC §2)
GOOD_LOSS, GOOD_TOP3_LOSS = 3.0, 5.0
INACCURACY, MISTAKE, BLUNDER = 10.0, 20.0, 30.0
CRITICAL_GAP, MEDIUM_GAP = 15.0, 5.0
REAL_THREAT = 15.0


def wp(cp: float) -> float:
    """Win% for the side whose POV cp is in (Lichess formula)."""
    cp = max(-10000, min(10000, cp))
    return 50 + 50 * (2 / (1 + math.exp(-0.00368208 * cp)) - 1)


def classify(loss: float, is_best: bool, rank: int | None) -> str:
    if is_best:
        return "best"
    if loss <= GOOD_LOSS or (rank is not None and rank < 3 and loss <= GOOD_TOP3_LOSS):
        return "good"
    if loss < INACCURACY:
        return "imprecise"
    if loss < MISTAKE:
        return "inaccuracy"
    if loss < BLUNDER:
        return "mistake"
    return "blunder"


def needs_explaining(cls: str, wp_before: float, wp_after: float) -> bool:
    if cls in ("best", "good"):
        return False
    if wp_before <= 10 and wp_after <= 10:
        return False
    if wp_before >= 97 and wp_after >= 97:
        return False
    return True


def criticality(gap: float | None) -> str:
    if gap is None:
        return "easy"
    return "critical" if gap >= CRITICAL_GAP else "medium" if gap >= MEDIUM_GAP else "easy"


def material(board: chess.Board, color: bool) -> int:
    return sum(VALUE[p.piece_type] for p in board.piece_map().values() if p.color == color)


def material_balance(board: chess.Board, color: bool) -> int:
    return material(board, color) - material(board, not color)


def piece_label(board: chess.Board, sq: int) -> str:
    """e.g. 'knight on f3'."""
    p = board.piece_at(sq)
    return f"{NAME[p.piece_type]} on {chess.square_name(sq)}" if p else chess.square_name(sq)


def hanging(board: chess.Board, side: bool, min_value: int = 3) -> list[dict]:
    """Pieces of `side` (value >= min_value) that are attacked and either undefended or attacked by a
    lower-value piece. Same rule as chess-analysis/scripts/review.py, extended with the attacker list."""
    out = []
    for sq, pc in board.piece_map().items():
        if pc.color != side or pc.piece_type == chess.KING or VALUE[pc.piece_type] < min_value:
            continue
        att = board.attackers(not side, sq)
        if not att:
            continue
        defenders = board.attackers(side, sq)
        lowest = min(VALUE[board.piece_at(a).piece_type] for a in att)
        if not defenders or lowest < VALUE[pc.piece_type]:
            out.append({"square": chess.square_name(sq), "piece": NAME[pc.piece_type],
                        "attackers": [chess.square_name(a) for a in att],
                        "defenders": [chess.square_name(d) for d in defenders]})
    return out


def pv_san(board: chess.Board, pv: list[str], limit: int = 12) -> list[str]:
    b = board.copy()
    out = []
    for u in pv[:limit]:
        m = chess.Move.from_uci(u)
        if not b.is_legal(m):
            break
        out.append(b.san(m))
        b.push(m)
    return out


def accuracy_from_loss(loss: float) -> float:
    """Lichess per-move accuracy from win% lost."""
    return max(0.0, min(100.0, 103.1668 * math.exp(-0.04354 * loss) - 3.1669))
