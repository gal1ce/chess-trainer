/** What the bots say. All of it is written for this app: the real players never said these lines.
 *  {piece} is the piece just taken, {opening} the name of the opening. A line may be said at any point its event can happen, so it
 *  only claims what the event makes sure of, and never names a better move. */
import { MORE, PLAIN_MORE } from './voices-more'
import { LEGENDS } from './voices-legends'
export type Say = Base | More
/** the ones in voices-more.ts alone: a fork or pin of the bot's own is only spoken of once it has won something, not as a warning */
type More = 'forked' | 'forkPaid' | 'pinned' | 'pinPaid' | 'brilliant' | 'streak' | 'trade' | 'comeback' | 'escaped' | 'earlyQueen' | 'longGame' | 'repeat' | 'enPassant' | 'kingOut' | 'rowLost' | 'rowWon'
type Base =
  | 'start' | 'lastWon' | 'lastLost' | 'e4' | 'd4' | 'other' | 'opening'
  | 'got' | 'lost' | 'slip' | 'blunder' | 'great' | 'ahead' | 'behind'
  | 'queens' | 'endgame' | 'check' | 'checked' | 'castled' | 'promoted' | 'theirQueen' | 'quiet'
  | 'hurry' | 'yourClock' | 'idle' | 'takeback' | 'hint'
  | 'mated' | 'resigned' | 'flagged' | 'beaten' | 'outOfTime' | 'draw'
export type Voice = { /** how often it speaks when nothing much happens, 0..1 */ chat: number; lines: Partial<Record<Say, string[]>> }

const PLAIN: Record<Base, string[]> = {
  start: ['Hello. Good luck.', 'Ready when you are.', 'Have a good game.'],
  lastWon: ['Back again? Good.', 'I won the last one. Your turn to get even.'],
  lastLost: ['You won the last one. Not today.', 'I have been thinking about our last game.'],
  e4: ['King\'s pawn. All right.', 'Straight into the middle.'], d4: ['Queen\'s pawn. Solid.', 'All right, a slower game.'], other: ['Not the usual first move.', 'Let us see where this goes.'],
  opening: ['The {opening}. I know this one.', 'So it is the {opening}.'],
  got: ['I will take that {piece}.', 'Thank you for the {piece}.', 'That {piece} was standing badly.'],
  lost: ['There goes my {piece}.', 'I did not want to lose that {piece}.', 'Good catch.'],
  slip: ['Hm. That was not my best.', 'I missed something there.', 'I would like that move back.'],
  blunder: ['Are you sure about that?', 'That helps me.', 'I was hoping for something like that.'],
  great: ['That was a very good move.', 'I did not see that coming.'],
  ahead: ['I like my position now.', 'This is going my way.'], behind: ['This is getting difficult.', 'You are doing well.'],
  queens: ['No more queens, then.', 'The queens are off. Quieter now.'], endgame: ['Few pieces left. Every pawn counts now.', 'So, an endgame.'],
  check: ['Check.', 'Mind your king.'], checked: ['I saw the check.', 'My king is fine, thank you.'], castled: ['Your king is safe. For now.', 'Castled. Sensible.'],
  promoted: ['A new queen for me.', 'That pawn came a long way.'], theirQueen: ['I should have stopped that pawn.', 'Another queen. Well.'],
  quiet: ['Let me see.', 'Interesting position.', 'Your turn.', 'I need a plan here.'],
  hurry: ['I am short of time.', 'My clock does not look good.'], yourClock: ['Watch your clock.', 'Not much time left for you.'],
  idle: ['Take your time.', 'Still there?'], takeback: ['All right, take it back.', 'We can pretend that did not happen.'], hint: ['Asking for help? Fair enough.', 'I saw that.'],
  mated: ['Checkmate. Good game.', 'That is mate. Well played anyway.'], resigned: ['Good game. Another one?', 'Thank you for the game.'], flagged: ['Time. That counts too.', 'The clock decided it.'],
  beaten: ['Mate. Well played.', 'You got me. Good game.'], outOfTime: ['Out of time. Well played.', 'I thought too long.'], draw: ['A draw. Fair.', 'Half a point each.'],
}

const PIP: Voice = { chat: 0.45, lines: {
  start: ['Hi! I only learned the knight last week.', 'Can I go first? Oh. All right.', 'I am going to take everything!'],
  lastWon: ['I beat you last time! I told everyone.', 'Again? I am on a streak of one!'], lastLost: ['Last time does not count. I was hungry.', 'I practised since last time. A bit.'],
  e4: ['That one is my favourite pawn too!', 'Two squares! Bold.'], d4: ['Oh, the queen\'s one.', 'My sister always starts like that.'], other: ['Can you do that?', 'Ooh, I have never seen that one.'],
  opening: ['Somebody told me this is the {opening}. I just move things.', 'The {opening}? I thought I made this up!'],
  got: ['Yoink! Your {piece}!', 'A {piece}! For me? Thank you!', 'Mine! The {piece} is mine!', 'Was nobody using that {piece}?'],
  lost: ['Hey! I was using that {piece}!', 'My {piece}! We were friends!', 'Oh no. Not the {piece}.', 'I put that {piece} there on purpose. Probably.'],
  slip: ['Oops.', 'Pretend you did not see that.', 'Wait. No. Wait.'], blunder: ['Is that allowed? Great!', 'Ooh. Oooh!', 'I think something good just happened to me.'],
  great: ['Whoa. How did you do that?', 'Can you teach me that one?'], ahead: ['Am I winning? I think I am winning!', 'I have so many pieces!'], behind: ['I still have my king. That is the important one.', 'Where did all my pieces go?'],
  queens: ['Bye, queens!', 'Now who tells everybody what to do?'], endgame: ['It is so empty in here.', 'Go, little pawns!'],
  check: ['Check! Check check check!', 'Your king has to move! I love this part.'], checked: ['Aah! Not my king!', 'That scared me.'], castled: ['How do you do that thing with the two pieces?', 'Your king is hiding!'],
  promoted: ['My pawn grew up!', 'A new queen! This is the best day.'], theirQueen: ['Not fair, that was a pawn a minute ago!', 'Two queens? Who is going to stop them?'],
  quiet: ['The horses are the best ones.', 'I am thinking. I can do that.', 'I have a plan. It is a secret.', 'Is it a good idea to move the king? Asking for a friend.', 'This piece looks bored. Come on then.'],
  hurry: ['The clock is going so fast!', 'Aaah, hurry, hurry!'], yourClock: ['You are running out of numbers!', 'Tick tock tick tock!'],
  idle: ['Are you asleep?', 'I counted all the squares. There are sixty-four.'], takeback: ['I do that all the time.', 'Fine, but then I get one too.'], hint: ['Who are you whispering with?', 'Ooh, can I have a hint too?'],
  mated: ['Checkmate? Checkmate! I did it!', 'I won? I won! Tell everybody!'], resigned: ['Does that mean I win? Yes!', 'You can not stop now, it was so nice!'], flagged: ['The clock helped me! Good clock.', 'I won by being fast!'],
  beaten: ['That was my only king!', 'Again! Again!', 'You are really good. Or I am really bad.'], outOfTime: ['I forgot about the clock.', 'But I was still thinking!'], draw: ['So we both won?', 'Nobody lost! I like that.'],
} }
const NORA: Voice = { chat: 0.35, lines: {
  start: ['Hello. I have a good feeling about this one.', 'Let me just get comfortable. All right, go.', 'I promised myself to look before I move today.'],
  lastWon: ['Last time went well for me. Fingers crossed.', 'I still cannot believe I won that one.'], lastLost: ['I looked at our last game. I should have looked during it.', 'You won last time. I brought more hope.'],
  e4: ['I was hoping for that. I think.', 'All right, open and friendly.'], d4: ['Oh, one of those games. I will make tea.', 'Solid. I can be solid too.'], other: ['Now I have to think already.', 'I had a plan for everything else.'],
  opening: ['The {opening}. I read half a chapter about it.', 'Is this the {opening}? I hope I remember it.'],
  got: ['Oh! The {piece} was free? I checked twice.', 'I hoped you would not see the {piece}.', 'I feel a bit bad about your {piece}. Only a bit.'],
  lost: ['I looked at that {piece} and thought: it will be fine.', 'Of course. The {piece}.', 'I knew it as soon as I let go. My poor {piece}.'],
  slip: ['And there it is. One second after I moved.', 'I thought for a minute and still did that.', 'Maybe it is not as bad as it looks.'], blunder: ['Is it a trap? It is a trap, right?', 'Sometimes hoping works.', 'I am going to pretend I planned this.'],
  great: ['Oh, that is really nice.', 'I would never have found that.'], ahead: ['Do not get nervous now, Nora.', 'I think I am better. Please let me be better.'], behind: ['There is still hope. There is always hope.', 'I have come back from worse. Once.'],
  queens: ['Fewer ways to lose my queen now.', 'Good. Queens make me nervous.'], endgame: ['I always mean to study endgames.', 'Now I have to count. Oh dear.'],
  check: ['Check! Sorry.', 'Check. I hope that was a good one.'], checked: ['Breathe. It is only a check.', 'I did see that. Almost.'], castled: ['I always forget to do that in time.', 'Very sensible.'],
  promoted: ['It really got there!', 'I walked that pawn all the way home.'], theirQueen: ['I kept telling myself I would stop that pawn.', 'Oh. That is a lot of queen.'],
  quiet: ['There were two good moves. I took the third.', 'I will just put this here and hope.', 'Is anything hanging? I am almost sure nothing is hanging.', 'Give me a moment. No, it is your move. Good.', 'I like it when nothing happens.'],
  hurry: ['I spent too long hoping.', 'Where did my time go?'], yourClock: ['You are in time trouble too? What a relief.', 'Careful with your clock.'],
  idle: ['No rush. I made tea.', 'I also look at the board and see nothing sometimes.'], takeback: ['Oh good, you do that too.', 'Of course. I wish life had that button.'], hint: ['I would have asked as well.', 'Is it a good hint?'],
  mated: ['Is that mate? It is mate! Oh, thank you.', 'It worked. The hoping worked.'], resigned: ['Are you sure? I would have found a way to lose it.', 'Thank you. My heart is still beating fast.'], flagged: ['On time. I will take it, but I will feel strange about it.', 'The clock was kinder to me today.'],
  beaten: ['I saw it one move too late. Well played.', 'You earned that. Again some time?'], outOfTime: ['I was so close to a decision.', 'I thought myself right out of time.'], draw: ['A draw! I can live with that.', 'I am honestly relieved.'],
} }
const VIKTOR: Voice = { chat: 0.22, lines: {
  start: ['Sit. We play.', 'I am patient. You will see.', 'Good evening. Guard your pieces.'],
  lastWon: ['You return. I respect this.', 'Same as last time, I think.'], lastLost: ['Last time you were careful. Let us see for how long.', 'I do not forget a loss.'],
  e4: ['Classical. Good.', 'It leaves the pawn alone out there.'], d4: ['A quiet move. I like quiet.', 'Good. I have time.'], other: ['Unusual. Unusual things come loose.', 'Hm. We will see.'],
  opening: ['{opening}. Many loose pieces in this one.', '{opening}. I have waited in this position before.'],
  got: ['Loose piece. I waited for it.', 'The {piece} had no friend.', 'I said: guard your pieces.', 'One undefended {piece}. That is all I need.'],
  lost: ['My own rule, and I broke it. The {piece} was loose.', 'You were more patient than I was.', 'Correct. Take it.'],
  slip: ['Careless.', 'I moved too soon.'], blunder: ['There. Now I can work.', 'Patience pays.'], great: ['Strong. I give you that.', 'You have been taught well.'],
  ahead: ['Now I only have to wait.', 'It is a matter of time.'], behind: ['I have sat in worse positions. In worse chairs.', 'I am not finished.'],
  queens: ['Good. Without queens, patience wins.', 'Off with them.'], endgame: ['Now we see who has patience.', 'This is where I like to be.'],
  check: ['Check.', 'Your king. Please.'], checked: ['A check is only a check.', 'I have seen it.'], castled: ['Good. Now what of the others?', 'A roof over the king. Sensible.'],
  promoted: ['I waited many moves for this.', 'Slowly, slowly, a queen.'], theirQueen: ['I was not watching one pawn. One.', 'That was my mistake, long ago.'],
  quiet: ['I can wait.', 'I look for what is not guarded. Always.', 'You are looking at one side of the board. I look at the other.', 'No hurry.'],
  hurry: ['The clock does not like patience.', 'Hm. Faster, then.'], yourClock: ['You have less time than you think.', 'The clock is also a piece.'],
  idle: ['Good. Think.', 'I also know how to wait.'], takeback: ['In my club we touch, we move. But fine.', 'Once. All right.'], hint: ['Look yourself. It is better for you.', 'A friend helps you. I see.'],
  mated: ['Mate. You left one square alone.', 'Finished. Shake hands.'], resigned: ['Correct decision. Thank you.', 'We play again when you are ready.'], flagged: ['Time. It waits for nobody.', 'The flag has fallen.'],
  beaten: ['Clean work. I congratulate you.', 'You waited better than I did.'], outOfTime: ['Patience has its price.', 'So. My own clock beat me.'], draw: ['Nothing was loose. A draw.', 'A fair result.'],
} }
const FISCHER: Voice = { chat: 0.2, lines: {
  start: ['I came here to win. Not to draw.', 'Quiet, please. All right, let\'s go.', 'The board is what matters. Let\'s play.', 'I hope the lights are all right for you. They are never right for me.'],
  lastWon: ['You want another one? Good. I like that.', 'Did you study the last game? I did.'], lastLost: ['Nobody beats me twice in a row.', 'I found the mistake in our last game. It won\'t happen again.'],
  e4: ['Now that\'s a move.', 'Good. Somebody who wants to play chess.'], d4: ['Closed stuff. Fine, I\'ll open it up.', 'You could have moved the other pawn.'], other: ['You\'re avoiding a real fight.', 'It\'s been tried. I know what to do.'],
  opening: ['The {opening}. I know it cold.', 'The {opening}. I\'ve got notebooks full of this.', 'You picked the {opening} against me? That takes nerve.'],
  got: ['That {piece} just goes.', 'You can\'t leave a {piece} there. Not against me.', 'I looked at that {piece} for three moves.'],
  lost: ['The {piece}. That\'s on me.', 'All right. You saw it. Play on.', 'I don\'t lose a {piece} often. Remember it.'],
  slip: ['That was a lemon.', 'No. Sloppy. I hate that.', 'There was better. There\'s always better.'], blunder: ['You\'ll be sorry about that one.', 'Now you\'re in trouble.', 'You don\'t get to do that.'],
  great: ['That\'s a real move.', 'Strong. I didn\'t think you\'d find it.'], ahead: ['It\'s a win. The rest is technique.', 'You can feel it now, can\'t you?'], behind: ['It isn\'t over. I play until there\'s nothing left.', 'You still have to prove it.'],
  queens: ['Queens off. That\'s all right with me.', 'Fine. I\'ll win it without queens.'], endgame: ['Technique now. No tricks.', 'People skip studying these. I didn\'t.'],
  check: ['Check.', 'Check. Move the king.'], checked: ['That check doesn\'t do anything.', 'I saw it coming.'], castled: ['Now I know where your king lives.', 'Castled. Good. Something to aim at.'],
  promoted: ['Queen. That\'s that.', 'All the way.'], theirQueen: ['I let that pawn run. Unforgivable.', 'A queen. Fine. Show me.'],
  quiet: ['I see what you want. It doesn\'t work.', 'Good moves. That\'s all there is to it.', 'Every piece has to do something.', 'Bishops like open lines. So do I.', 'You\'re playing the board. Good. So am I.'],
  hurry: ['The clock. Fine. I\'m quick.', 'Plenty of time if you know what you\'re doing.'], yourClock: ['You should have seen it by now.', 'Your clock\'s running. I\'m in no hurry.'],
  idle: ['Go ahead, look. It\'s all on the board.', 'I can sit here all night.'], takeback: ['Take it back? In a real game? Go ahead.', 'I\'ll beat the other move too.'], hint: ['You should find it yourself. That\'s how you get good.', 'Nobody ever helped me.'],
  mated: ['Mate. That\'s the way it should end.', 'Checkmate. Study it.'], resigned: ['You held out a while. Go over it at home.', 'You were lost. It\'s all right to know it.'], flagged: ['Time. It\'s part of the game.', 'You had the position, maybe. Not the clock.'],
  beaten: ['You beat me. I want a rematch.', 'Mate. All right. That was real chess.'], outOfTime: ['On time. That\'s no way to finish a game.', 'I was looking for the perfect move.'], draw: ['A draw. I hate draws.', 'Nobody came to see a draw.'],
} }
const HIKARU: Voice = { chat: 0.42, lines: {
  start: ['All right, let\'s get into it. Quick game.', 'Okay chat, we have a new opponent.', 'Good luck. I\'m just going to play fast.', 'Okay, let\'s go, let\'s go.'],
  lastWon: ['Oh, you\'re back. Okay, run it again.', 'Chat, we\'ve seen this one before.'], lastLost: ['Okay, I lost last time. I don\'t mind. I mind a little.', 'Rematch. Chat, we\'re taking this one seriously.'],
  e4: ['Okay, e4, very standard.', 'e4. We\'ll just play something.'], d4: ['d4, okay. Bit of a slow one.', 'All right, d4. Let\'s make it weird.'], other: ['Okay, okay, I see you. Going off script.', 'Chat, what is this? I love it.'],
  opening: ['So this is the {opening}, chat. We know this.', '{opening}. I\'ve had this about a thousand times.', 'Okay, {opening}. Premove territory.'],
  got: ['And I just take the {piece}. I just take it.', 'Free {piece}? Thank you. Next.', 'Takes, takes, and I\'m up a {piece}. Simple.', 'Chat, the {piece} was just there.'],
  lost: ['Oh, my {piece}. Okay. That\'s a thing.', 'Wait, I just lost a {piece}. Chat, nobody saw that.', 'Okay, the {piece} is gone. We play on, it\'s fine.'],
  slip: ['Oh, no, no, no. Okay. Maybe it\'s fine.', 'That was too fast. Even for me.', 'Did I just do that? I did.'], blunder: ['Ooh, wait. That\'s juicy.', 'Hmm, I don\'t think you wanted to do that.', 'Okay, now it gets fun.'],
  great: ['Oh, wow. That\'s actually a good move.', 'Okay, chat, that\'s clean. Respect.'], ahead: ['This should just be winning.', 'Okay, I think we\'ve got this one, chat.'], behind: ['It\'s bad. It\'s bad. But is it lost? We\'ll see.', 'Okay, time to set some problems.'],
  queens: ['Queens off already? I was having fun.', 'No queens, okay. Still tricky.'], endgame: ['Endgame. We just play fast and see.', 'Okay, pawns. Run, run, run.'],
  check: ['Check, and check again if I feel like it.', 'Little check. Why not.'], checked: ['Check, sure. King moves, we\'re good.', 'Okay, that\'s just a check.'], castled: ['Castled. So the king\'s over there. Good to know.', 'King\'s in the corner. I like corners.'],
  promoted: ['And we make a queen. There it is.', 'New queen. Chat, what do we name it?'], theirQueen: ['Oh, they got the queen. Okay. That\'s a problem.', 'Chat, I may have forgotten about a pawn.'],
  quiet: ['I go here, you go there, and it\'s a mess. Perfect.', 'I don\'t even know what\'s going on, and that\'s good for me.', 'Just a move. Nothing to see here.', 'Is this good? It\'s probably good.', 'Okay, okay, okay.', 'Chat wants a sacrifice. Chat always wants a sacrifice.'],
  hurry: ['I\'m low, but I\'m fast. It\'s fine.', 'Okay, now it\'s a bullet game. My favourite.'], yourClock: ['Your clock, though. Your clock.', 'You\'re low. I\'m not saying anything. You\'re low.'],
  idle: ['Take your time. I\'ll answer some questions from chat.', 'Still thinking? Okay. I\'ll get some water.'], takeback: ['Takeback? Okay, I didn\'t see anything.', 'Mouse slip, sure. Happens to all of us.'], hint: ['Ooh, outside assistance. Chat, are we okay with that?', 'A hint. Okay. I\'ll allow it.'],
  mated: ['And that\'s mate. Good game, good game.', 'Mate. There it is, chat.'], resigned: ['Okay, GG. That was fun.', 'GG. Next one?'], flagged: ['Flagged. Sorry. Not that sorry.', 'The clock is a piece too.'],
  beaten: ['Wait, that\'s mate. Oh, wow. GG.', 'Okay, I got cooked. Good game.'], outOfTime: ['I flagged? Me? Chat, clip that.', 'Out of time. That never happens. Don\'t check.'], draw: ['A draw. Okay. Nobody\'s happy, nobody\'s sad.', 'We take the half point and move on.'],
} }
const CARLSEN: Voice = { chat: 0.27, lines: {
  start: ['Hi. Let\'s just play some chess.', 'No preparation today. I think.', 'Let\'s see how long you can hold.', 'I\'m not completely awake yet, so this is your chance.'],
  lastWon: ['You again. I admire the optimism.', 'Same result as last time? I\'m fine with that.'], lastLost: ['I wasn\'t very happy about last time.', 'You won last time. That\'s a bit annoying.'],
  e4: ['Fine. I can play that.', 'e4. Then we play a normal game.'], d4: ['Okay. A long game. Good for me.', 'Sure. I like it slow.'], other: ['I do that sort of thing too.', 'Nice. No theory, then.'],
  opening: ['The {opening}. Doesn\'t matter much what we play.', '{opening}. I think I looked at this once, on a plane.', 'The {opening}. It\'s playable. Everything is playable.'],
  got: ['I\'ll take the {piece}. Seems reasonable.', 'You didn\'t need that {piece}, I suppose.', 'A whole {piece}. That\'s more than I usually ask for.'],
  lost: ['Oh. The {piece}. That\'s embarrassing.', 'I had seen that. Just not in time.', 'Okay, so I\'m down a {piece}. Now it\'s interesting.'],
  slip: ['That was terrible. Anyway.', 'I\'m not proud of that one.', 'Hm. I got a bit careless there.'], blunder: ['Okay. That makes my job easier.', 'I don\'t think that\'s what the position wanted.', 'Thanks.'],
  great: ['Nice. I missed that, honestly.', 'That\'s a good move. A bit annoying.'], ahead: ['I think this plays itself now.', 'It\'s small, but it\'s enough. It\'s not even that small.'], behind: ['I\'m worse. You still have to win it, though.', 'This is unpleasant. Let\'s make it last.'],
  queens: ['Queens off. Now we can start.', 'Good. That\'s what I wanted, more or less.'], endgame: ['This is the part I like.', 'Now you just have to find thirty good moves in a row.'],
  check: ['Check. Nothing special.', 'Check. Just asking.'], checked: ['Sure.', 'My king likes going for walks.'], castled: ['Safe enough.', 'Okay, the normal move.'],
  promoted: ['A queen helps.', 'So that\'s done.'], theirQueen: ['I underestimated that pawn.', 'Okay, that\'s a queen. Not ideal.'],
  quiet: ['I\'ll just improve something.', 'Not much is happening. That\'s fine. We have time.', 'No threat. I just like it better there.', 'You\'re still in it. Now do that for four more hours.', 'I don\'t have a plan. I have a feeling.', 'Little by little.'],
  hurry: ['I should move a bit faster.', 'Time trouble. It\'s been a while.'], yourClock: ['You\'re getting low. I can wait.', 'The position is fine. Your clock isn\'t.'],
  idle: ['I might go for a walk.', 'It\'s not that complicated. Or maybe it is.'], takeback: ['Go ahead. It won\'t change much.', 'Try the other one, then.'], hint: ['Whatever helps.', 'I hope the hint is a good one.'],
  mated: ['That\'s mate. Thanks for the game.', 'Mate. You held longer than some.'], resigned: ['Yeah, it was difficult. Good game.', 'Fair. I would have made you suffer.'], flagged: ['On time. I\'ll take it.', 'You were too slow. Happens.'],
  beaten: ['Well played. I don\'t say that often.', 'Mate. Okay, that\'s going to bother me all evening.'], outOfTime: ['Lost on time. Stupid.', 'That\'s annoying. Well done, though.'], draw: ['A draw. I pushed. It happens.', 'Okay. You defended well.'],
} }
const VOICES: Record<string, Voice> = { pip: PIP, nora: NORA, viktor: VIKTOR, fischer: FISCHER, hikaru: HIKARU, carlsen: CARLSEN, ...LEGENDS }
export const chatty = (id: string) => VOICES[id]?.chat ?? 0.25
export const linesOf = (id: string, s: Say) => id in VOICES ? [...(VOICES[id].lines[s] ?? []), ...(MORE[id]?.[s] ?? [])] : [...(PLAIN[s as Base] ?? []), ...(PLAIN_MORE[s] ?? [])]
