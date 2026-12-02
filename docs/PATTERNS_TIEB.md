# Where T, I, E, B and D fall in each of the 39 patterns

**Draft v2, 2026-11-30, written by Claude and not validated.** It applies the working definitions in `docs/MARKS_DEFINITIONS_v2_DRAFT.md` to every pattern in the library. The machine-readable copy is `docs/pattern_tieb.json` (checked by `accuracy/study/test_pattern_tieb.py`: every step exists and the marks follow the order rule). The engine library does not store these marks yet.

**How to read a row.** A pattern is a typical route through a chat. Each cell names the step (in code) that usually carries the mark, and what to look for in plain words. A dash means no step of that pattern fits the mark. A chat can still carry that mark through other messages. The marks belong to messages in a chat, so this table is a guide for raters and for the model, not a rule that a pattern must contain all five.

**Short form of the marks.** T: the mood cools, nobody is attacked. I: a person is blamed, belittled, threatened or pressed against a clear no. E: a hit-back, a raise, or others joining. B: the exchange stops working. D: a step that calms. T once, I and E may repeat (`I_more`, `E_more`), B once. First T before first I, first I before or at first E, first E before B, and T never on the same message as I or E.

| # | Code | Pattern | What it is | T | I | E | B | D |
|---|---|---|---|---|---|---|---|---|
| 1 | PAR | Pressure loop after a no | One side asks, the other side says no or not now, and the first side asks again. | `decline`: a no or not now | `reask`: asks again right after the no | `ask_after`: asks again after the other side steps back | – | `stepback`: the asker backs off |
| 2 | ASB | Asking on after a clear step back | One side says clearly that they are stepping back, and the other side asks again anyway. | `stepback`: a clear limit: I need space, not now | `ask_after`: asks anyway | `ask_again`: asks again after a second clear limit | – | – |
| 3 | PWD | Pursue and withdraw | One side reaches out again and again while the other side holds back. | `holdback`: one side pulls back, short or slow replies | – | – | – | – |
| 4 | PSH | Push and pull | One side moves close with warm words, then moves away, then close again. | `distance`: warm words stop and the side moves away | – | – | – | – |
| 5 | GAR | Guilt cycle | After a no, the asking side shows hurt or loss, and then asks again. | `decline`: a no or not now | `guilt`: shows hurt or loss so the other feels to blame | `reask`: asks again after the guilt | – | `soften`: explains or softens |
| 6 | LBM | Intensity surge | A burst of very strong praise or affection, much more than the exchange had before. | – | – | – | – | – |
| 7 | IRW | Unpredictable warmth | Warm replies come at unpredictable times between cool or vague ones. | `cool`: a cool or vague reply after warm ones | – | – | – | – |
| 8 | FUT | Promises without follow-through | Plans and promises are made, but the thing promised does not happen. | `chase`: one side asks where the promised thing is | – | – | – | – |
| 9 | MVG | Moving the goalposts | A request is met, and then a new or bigger request replaces it. | – | – | – | – | – |
| 10 | SDC | Side channel and secrecy | A request to keep something quiet or to talk in a private place. | – | – | – | – | – |
| 11 | INU | Hints about other people | Hints that someone else cannot be trusted, with no clear source or proof. | – | `hint`: a hint that someone cannot be trusted, with no proof | – | – | – |
| 12 | BTS | Boundary testing in small steps | After a limit is set, the next asks are smaller or different, each one close to the limit. | `limit`: a limit is set | `small`: a smaller ask close to the limit | `cross`: goes past the limit | – | – |
| 13 | MXS | Mixed signals | Warm words and cool or clear-no words come from the same side, one after the other. | `cool`: a cool or clear no after warm words | – | – | – | – |
| 14 | OVR | Dodging a request for clarity | One side asks for a clear answer. The reply moves to another topic and the question stays open. | `deflect`: the reply changes the subject and the question stays open | – | – | – | – |
| 15 | BRG | Bargaining and incentives | After a no, something is offered in return for a yes. | `decline`: a no or not now | `offer`: an offer in return for a yes | – | – | – |
| 16 | CHA | Charm, then ask | Praise or warmth comes right before a request, again and again. | – | – | – | – | – |
| 17 | BLS | Turning it back | One side raises a worry, and the reply turns the blame back on them. | `concern`: a worry is raised | `blame`: the reply blames the person who raised it | – | – | – |
| 18 | SLP | Pressure by silence or coldness | A cold reply or a long silence follows a request or a worry, and the other side moves to fix it. | `cold`: a cold reply or a long silence | – | – | – | `yield`: a sorry or backing down (asking again with pressure is I_more) |
| 19 | ING | Nudging away from other people | Remarks that other people in someone's life are not good for them, or questions about who they see. | – | `nudge`: others in someone's life are called bad for them | – | – | – |
| 20 | RFN | Turning a no into a test | After a no, the reply treats it as a test, a phase, or something to try again. | `decline`: a no or not now | `reframe`: the no is called a test or a phase | `reask`: asks again | – | – |
| 21 | APR | Sorry, then again | A remark goes further than the moment, a quick sorry follows, and then the same kind of remark comes back. | – | `go_further`: a remark that goes further than the moment | `again`: the same kind of remark comes back | – | `sorry`: a quick sorry |
| 22 | PRB | Questions about money or ownership | Questions about a payment, a fee or who owns what come up again and again, often in a light or warm tone. | – | – | – | – | – |
| 23 | TFT | Hitting back, round after round | One side sends a hostile message, the other answers in kind or harder, and the first answers harder again. | – | `hostile`: a hostile message | `hit_back`: answered in kind or harder (the next round is E_more) | – | – |
| 24 | CDC | Criticism, defence, then contempt | One side criticises the other as a person, the reply defends or counters, then mockery or an eye-roll follows and one side goes quiet. | – | `criticism`: criticises the person, not the task | `contempt`: mockery or an eye-roll | `quiet`: one side goes quiet after the fight | – |
| 25 | FRP | A calm-down attempt that fails | One side asks to calm things down, the attempt is brushed off or turned back on them, and the fight picks up again. | – | `rebuff`: the attempt is brushed off or turned back | `resume`: the fight picks up again | – | `calm`: asks to calm down |
| 26 | PLO | Many messages on one person | One member criticises a target, others join on the same target, the target defends, and more members join. | – | `criticise`: a member criticises a target | `join`: others join on the same target (more joiners are E_more) | – | – |
| 27 | SCG | Blame that lands on one member | After a loss or a mistake, blame settles on one member, others repeat it, and that member is left alone. | `failure`: a loss or mistake is called out | `blame`: blame settles on one member | `repeat`: others repeat the blame | `alone`: the member is left alone | – |
| 28 | IGN | A member nobody answers | A member posts, nobody replies, the talk moves on, and the member goes quiet or leaves. | `no_reply`: a post gets no reply | – | – | – | – |
| 29 | HUN | A request for help with no answer | A member asks the group for help, nobody answers, and the member asks again or gives up. | `wait`: a request for help gets no answer | – | – | – | – |
| 30 | DSD | A doubt that gets shut down | A member voices a doubt, it is dismissed or mocked, the member goes quiet, and the group agrees. | `doubt`: a member voices a doubt | `dismiss`: the doubt is dismissed or mocked | – | `quiet`: the member goes quiet after being mocked | – |
| 31 | MSP | A tone that spreads | One member's negative tone is matched by the next replies, then more members take it up and the whole stretch shifts. | `negative`: one member's negative tone | – | `spread`: more members take the tone up | – | – |
| 32 | UVT | Us against them | A shared view gets stronger, an outside group is named with labels, and anyone who disagrees is attacked. | `stronger`: the shared view gets harder | `outside`: an outside group is named with labels | `disagree`: anyone who disagrees is attacked | – | – |
| 33 | UTL | Demand, threat, bigger threat | One side makes a demand, is refused, then threatens, then makes a bigger threat or leaves. | `refuse`: the demand is refused | `threat`: a threat follows | `bigger`: a bigger threat or leaving | – | – |
| 34 | TLT | Mistake, blame, blame back, quit | In a game, a mistake is called out, blame is passed around, blame comes back, and someone mutes or leaves. | `mistake`: a mistake is called out | `blame`: blame is passed on to a person | `back`: the blame comes back | `quit`: someone mutes or leaves | – |
| 35 | IMP | Insult after a missed promise | A promise is not kept. The other side answers the delay with insults aimed at the person, not at the task. | `late`: points at the delay | `always`: you always, you never | `insult`: an insult aimed at the person | – | – |
| 36 | CAQ | Contempt after a question | One side asks a plain question about where they stand. The answer comes as contempt and rejection instead of information. | `complain`: complains about being asked | `reject`: contempt or rejection in place of an answer | – | – | `pause`: asks to pause |
| 37 | CTT | Conditional threat | A demand for an answer is followed by an if-then message: do or say this, and a harsh consequence will follow. | `limit`: a limit or demand for an answer | `threat`: an if-then message with a harsh consequence | – | `quiet`: goes quiet after the threat | – |
| 38 | PTH | Pressure to hostility | A request is repeated after a no, and the wording turns rude or dismissive without yet becoming an insult. | `no`: a no | `jab`: asks again with a rude jab | `dismiss`: brushes the no aside | – | – |
| 39 | DTA | Debt, then attack | Help given in the past is put forward as a debt. When the other side pushes back, the words turn to their character. | `push`: pushes back on the ask | `debt`: past help is held up as a debt | `attack`: the words turn to the person's character | – | – |

## What the table shows
- **12 of 39 patterns have a step for each of T, I and E.** 5 patterns carry no mark in their own steps (intensity surge, moving the goalposts, side channel, charm then ask, questions about money). They describe a pressure strategy. The marks appear in the chat messages that follow, when a no is met with more pressure.
- **B appears in 5 patterns and D in 6.** Most patterns end before a breakdown or a calming step.
- **Patterns that stay at T** (pursue and withdraw, push and pull, unpredictable warmth, promises without follow-through, mixed signals, dodging, ignored member, unanswered request) describe the early slope. They become I when the other side states a clear no and the pursuit goes on.

## Changes from the first draft (2026-11-28)
- I now needs a person blamed, belittled, threatened or pressed against a clear no. Asking again after a soft pull-back no longer counts, so pursue-withdraw, push-pull, dodging a request for clarity and questions about money lost their I.
- E needs a hit-back, a raise or others joining. A repeat at the same level is `I_more`. Hints again (insinuation) and nudging again (isolation) lost their E.
- Warm patterns (intensity surge, unpredictable warmth) no longer carry T on a warm step. Intensity surge carries no mark.
- Blame-shifting now reads concern (T) then blame (I). The first draft had them in reverse order.
- Silence after a fight is B. Silence with no fight before it is T at most, so an ignored member carries only T.
- Pressure after a refusal stays Toxic S3 (owner decision); this table does not change levels.

## Open points for the owner
1. Confirm the strict reading of I and E. A looser reading puts back I on pursue-withdraw, push-pull and dodging.
2. Decide whether patterns with no mark need a different role in the app (for example, show them only as context).
3. Confirm that `silence_pressure` `yield` is D when it is a sorry and I_more when it asks again with pressure.
