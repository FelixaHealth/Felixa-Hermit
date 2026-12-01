# The Felixa Predictive Analytics Model: a Bayesian forecast of escalation, conflict, empathy and healthy talk in written conversation

Basis for a white paper. Scope: what is forecast, the notation, the equations, the algorithm, the properties of the model and the research behind each choice. It leaves out software, internal tests and project decisions.

## Abstract

The Felixa Escalation Model (FEM) reads a written chat message by message and assigns each message a stage from S0 (constructive or neutral) to S4 (breakdown). Predictive analytics takes that stage record and asks what the next stretch of the chat is likely to look like. It answers four questions: will the conversation reach a higher stage (escalation), will a new hostile incident occur (conflict), will empathy stay as common as it was early in the chat (empathy), and will the conversation stay calm (healthy talk).

Every answer is a probability with a range, produced by a Bayesian model. Each probability starts from a low prior, because most conversations stay calm, and the evidence in the chat updates it. Escalation uses a first-order Markov chain over four stage levels with Dirichlet-distributed transition rows. Conflict and healthy talk use Beta posteriors over the share of stretches that contain an incident or stay calm, with older stretches counted a little less. Empathy compares the recent rate of empathic messages with the rate in the first half of the chat. The model needs no training data from other chats, forecasts only from the chat in front of it, and reports its own track record on that chat next to every number.

The model rests on standard, well-tested statistical tools: conjugate Bayesian updating, Markov models of interaction sequences, discounted evidence and rolling-origin evaluation. Research on conversation shows that early signs of derailment exist and that forecasts of them are modest. The model therefore reports a range with every probability and compares itself with a plain guess.

---

## 1. What is forecast, and what is not

The model forecasts **the chat**, not the people in it. Each forecast describes the next 20 messages or so of a conversation that has already shown a certain pattern. A forecast is a probability, for example "a 7% chance that a new hostile incident occurs in the next 20 messages, with a range of 0 to 24%". It is never a verdict about a person, a statement of intent, or advice.

Four events are forecast.

| Card | Event | Reading |
|---|---|---|
| Escalation | the stage level goes higher than it is now, in the next four stretches | a higher number is worse |
| Conflict | a new hostile incident (stage S2 or higher) occurs in at least one of the next four stretches | a higher number is worse |
| Empathy | the rate of empathic messages stays at least as high as in the first half of the chat | a higher number is better |
| Healthy talk | at least three of the next four stretches are calm, with no incident | a higher number is better |

Forecasts depend on what the stage record contains. A chat read without stages cannot be forecast, and a chat with too few messages receives no forecast.

## 2. Inputs and notation

### 2.1 From messages to stretches

FEM gives each message $n$ a stage $s_n \in \{0,1,2,3,4\}$ and may mark it with empathy. The forecast model groups messages into consecutive **stretches** of $m$ messages each:

$$m = \max\left(5, \left\lceil N/60 \right\rceil\right), \qquad K = \lfloor N/m \rfloor,$$

where $N$ is the number of messages and $K$ the number of complete stretches. A chat of up to 300 messages uses $m = 5$. Longer chats use longer stretches so that the model never works with more than about 60 stretches. A stretch is the smallest unit the model sees, because a single message carries too little information about direction.

For stretch $w = 1, \dots, K$ the model keeps three numbers:

$$\ell_w = \min\left(3, \max_{n \in w} s_n\right), \qquad y_w = \mathbb{1}\left[\max_{n \in w} s_n \ge 2\right], \qquad e_w = \#\{\text{empathy marks in } w\}.$$

$\ell_w$ is the **level** of the stretch: its highest stage, with S3 and S4 merged into one top level. $y_w$ marks a stretch that contains a **hostile incident** (stage S2 or higher). $c_w = \mathbb{1}[\ell_w = 0 \text{ and } y_w = 0]$ marks a **calm** stretch.

### 2.2 Forecast origin and horizon

A forecast is made at an **origin** $k$: the model sees only stretches $1, \dots, k$ and looks $H = 4$ stretches ahead. It forecasts from the first origin $k = 4$ (four stretches of evidence). A chat needs at least $k + 2 = 6$ stretches in total to receive a forecast. The page shows the forecast at the latest origin and lets the reader slide the origin back to see how the forecast moved.

## 3. The model

### 3.1 Bayesian framing

Each of the four quantities is a probability that the chat has not yet revealed fully. The model treats each probability as an unknown parameter with a prior distribution, updates it with the evidence in the chat, and forecasts with the posterior. The prior states what a conversation is expected to do before it has said anything: in the absence of evidence it stays calm. The evidence moves the posterior away from the prior, quickly when it is strong and slowly when it is thin. Because the posterior is a distribution, every forecast carries a range.

### 3.2 Escalation: a Markov chain with Dirichlet rows

**State model.** The level $\ell_w$ moves between four states $\{0,1,2,3\}$ from one stretch to the next. The model assumes a first-order Markov chain with transition matrix $P = (P_{ij})$:

$$\Pr(\ell_{w+1} = j \mid \ell_w = i) = P_{ij}.$$

Levels are ordered, and the chain can move up, stay or move down in one step. The model does not restrict moves to neighbouring levels.

**Prior.** Each row $P_{i\cdot}$ has an independent Dirichlet prior,

$$P_{i\cdot} \sim \mathrm{Dirichlet}(\alpha_{i0}, \alpha_{i1}, \alpha_{i2}, \alpha_{i3}), \qquad \alpha_{ij} = \begin{cases} S\,\pi & i = j,\\[2pt] S\,(1-\pi)/3 & i \neq j,\end{cases}$$

with prior strength $S = 1$ and persistence $\pi = 0.9$. The prior mean of every row stays in the current level with probability 0.9 and spreads the rest equally. The prior strength is one pseudo-stretch per row: one observed transition is as informative as the whole prior.

**Posterior.** Let $n_{ij}$ count the observed transitions from level $i$ to level $j$ among the first $k$ stretches:

$$n_{ij} = \#\{w < k : \ell_w = i,\ \ell_{w+1} = j\}.$$

Conjugacy gives the posterior row in closed form:

$$P_{i\cdot} \mid \text{data} \sim \mathrm{Dirichlet}(n_{i0} + \alpha_{i0}, \dots, n_{i3} + \alpha_{i3}).$$

**Forecast event.** Let $c = \ell_k$ be the current level. The event is "the level exceeds $c$ in at least one of the next $H$ stretches". For a drawn matrix $P$, the probability of that event follows from an absorbing chain. Let $d^{(0)}$ be the distribution that puts all mass on $c$, and let $\tilde{P}$ be $P$ restricted to the states $\{0, \dots, c\}$. Mass that moves to a level above $c$ is absorbed:

$$d^{(t)} = d^{(t-1)}\,\tilde{P}, \qquad h_t = \sum_{i \le c}\ d^{(t-1)}_i \sum_{j > c} P_{ij}, \qquad \mathrm{esc}(P) = \sum_{t=1}^{H} h_t.$$

At the top level ($c = 3$) there is no higher level, and the event becomes "the chat stays at the top level for all $H$ stretches": $\mathrm{esc}(P) = (P_{33})^H$.

**Forecast and range.** The model draws $D = 200$ matrices from the posterior and reports the mean as the forecast and the 10th and 90th percentiles as the range:

$$\hat p_{\mathrm{esc}} = \frac{1}{D}\sum_{d=1}^{D} \mathrm{esc}\big(P^{(d)}\big), \qquad \text{range} = \big[Q_{0.10},\ Q_{0.90}\big].$$

The range is a credible interval: with the model and the evidence taken as given, 80% of the plausible values lie inside it.

### 3.3 Conflict: a Beta posterior over incident stretches

**Model.** Each stretch contains an incident with unknown probability $\theta$, and stretches are treated as exchangeable inside the recent past. The incident indicators $y_w$ are Bernoulli draws with parameter $\theta$.

**Prior.** $\theta \sim \mathrm{Beta}(a_0, b_0)$ with $a_0 = 0.2$ and $b_0 = 3.8$. The prior mean is $a_0/(a_0+b_0) = 5\%$ and the prior strength is $a_0 + b_0 = 4$ pseudo-stretches. In words: before reading anything, about one stretch in twenty is expected to contain an incident, and four stretches of evidence are enough to outweigh that belief.

**Discounted evidence.** Older stretches count a little less than recent ones. With a discount factor $\delta = 0.95$ the stretch $t$ steps before the origin has weight $\delta^t$:

$$a_k = a_0 + \sum_{t=0}^{k-1}\delta^{t}\, y_{k-t}, \qquad b_k = b_0 + \sum_{t=0}^{k-1}\delta^{t}\,\big(1 - y_{k-t}\big).$$

The total weight of the evidence,

$$n_{\mathrm{eff}}(k) = \sum_{t=0}^{k-1}\delta^t = \frac{1-\delta^k}{1-\delta},$$

grows with the length of the chat and approaches $1/(1-\delta) = 20$ stretches. The posterior is $\theta \mid \text{data} \sim \mathrm{Beta}(a_k, b_k)$.

**Forecast event.** "At least one incident in the next $H$ stretches" has probability $1 - (1-\theta)^H$. Because the posterior is a Beta distribution, the forecast has an exact closed form:

$$\hat p_{\mathrm{conf}} = 1 - \mathbb{E}\big[(1-\theta)^H\big] = 1 - \prod_{j=0}^{H-1} \frac{b_k + j}{a_k + b_k + j}.$$

The page estimates the same quantity by sampling (200 draws) so that it can also draw a range. The closed form is used here to state the properties of the model.

### 3.4 Healthy talk: a Beta posterior over calm stretches

Let $q$ be the probability that a stretch is calm, with a flat prior $q \sim \mathrm{Beta}(1,1)$ and the same discounted updating:

$$a^{c}_k = 1 + \sum_{t=0}^{k-1}\delta^t\, c_{k-t}, \qquad b^{c}_k = 1 + \sum_{t=0}^{k-1}\delta^t\,\big(1 - c_{k-t}\big).$$

The event "at least three of the next four stretches are calm" has probability $4q^3(1-q) + q^4$ for a given $q$. The forecast averages it over the Beta posterior. The Beta moments $\mathbb{E}[q^m] = \prod_{j<m}(a+j)/(a+b+j)$ give the closed form

$$\hat p_{\mathrm{healthy}} = 4\,\mathbb{E}[q^3] - 3\,\mathbb{E}[q^4].$$

### 3.5 Empathy: is the recent rate at least the early rate?

Empathy asks whether empathic messages stay at least as common as in the first half of the chat. Let $r_0 = \max(0, k-8)$ and $h = \max(1, \lfloor k/2 \rfloor)$. The recent window covers stretches $r_0+1,\dots,k$ and the early window covers stretches $1,\dots,h$. With $E_{\mathrm{rec}}$ and $E_{\mathrm{early}}$ the empathy marks in each window and $M_{\mathrm{rec}} = (k-r_0)\,m$ and $M_{\mathrm{early}} = h\,m$ the numbers of messages, the two rates have Beta posteriors:

$$\rho_{\mathrm{rec}} \sim \mathrm{Beta}\big(1 + E_{\mathrm{rec}},\ 1 + M_{\mathrm{rec}} - E_{\mathrm{rec}}\big), \qquad \rho_{\mathrm{early}} \sim \mathrm{Beta}\big(1 + E_{\mathrm{early}},\ 1 + M_{\mathrm{early}} - E_{\mathrm{early}}\big).$$

The forecast is the posterior probability that the recent rate is at least the early rate, $\hat p_{\mathrm{emp}} = \Pr(\rho_{\mathrm{rec}} \ge \rho_{\mathrm{early}})$, estimated by sampling. The card appears only when empathy was read for the chat.

### 3.6 Reading rule: labels

For the two cards where a higher number is worse (escalation, conflict) the page labels the forecast **Likely worse** when $\hat p \ge 0.6$, **Likely better** when $\hat p < 0.4$ and **Open** in between. For the two cards where a higher number is better the labels swap. When no stretch up to the origin has any sign (every $\ell_w = 0$ and every $y_w = 0$) the escalation and conflict cards carry the label **No sign of it**. The thresholds 0.4 and 0.6 are display conventions, and the number and its range are the result.

## 4. The algorithm

```
INPUT   stage s[1..N] and empathy marks of a chat
SETTINGS  m = max(5, ceil(N/60));  H = 4;  Kmin = 4;  δ = 0.95
          prior S = 1, π = 0.9;  conflict prior (a0, b0) = (0.2, 3.8);  D = 200 draws

1  K = floor(N / m).  If K < Kmin + 2: stop (too few messages for a forecast).
2  For each stretch w in 1..K:  ℓ[w] = min(3, max stage in w);  y[w] = (max stage in w ≥ 2);
                                c[w] = (ℓ[w]=0 and y[w]=0);  e[w] = empathy marks in w.
3  For each origin k in Kmin..K:
   a  Escalation
        count n[i][j] for w < k;  cur = ℓ[k]
        repeat D times:
            for each row i draw g_ij ~ Gamma(n_ij + α_ij);  P_ij = g_ij / Σ_j g_ij
            esc_d = absorbing-chain probability of leaving level cur within H stretches (Section 3.2)
        p_esc = mean(esc_d);  range = (10th, 90th percentile)
   b  Conflict
        a_k = a0 + Σ δ^t y[k-t];   b_k = b0 + Σ δ^t (1 - y[k-t])
        repeat D times:  θ ~ Beta(a_k, b_k);  conf_d = 1 - (1 - θ)^H
        p_conf = mean(conf_d);  range = (10th, 90th percentile)
   c  Healthy talk
        a = 1 + Σ δ^t c[k-t];  b = 1 + Σ δ^t (1 - c[k-t])
        repeat D times:  q ~ Beta(a, b);  h_d = 4 q^3 (1-q) + q^4
   d  Empathy (only if empathy was read)
        rates ρ_rec, ρ_early as in Section 3.5;  p_emp = Pr(ρ_rec ≥ ρ_early) by sampling
   e  Backtest for each card (Section 6)
4  Report, for the chosen origin: each p with its range, its label and its backtest line.
```

Gamma and Beta draws come from a fixed-seed pseudo-random generator, so the same chat always gives the same numbers. The cost grows linearly with the number of stretches, and a chat of 300 messages (60 stretches) is forecast in a fraction of a second.

## 5. Properties of the model

### 5.1 What the prior does

A Bayesian forecast is never exactly zero. For a conversation that has been calm in every one of $k$ stretches, the closed form of Section 3.3 gives the chance of an incident in the next $H$ stretches, and its size depends on the prior. After $k$ calm stretches and no discounting, a Beta prior $(a_0, b_0)$ gives a one-stretch incident probability $a_0/(a_0 + b_0 + k)$. This is the rule of succession of Laplace, which uses $a_0 = b_0 = 1$. The prior is therefore a statement about the base rate and carries real weight when evidence is thin.

The table shows the closed-form forecast for a chat that was calm in every stretch, at $H = 4$ and $\delta = 0.95$. The conflict column compares three priors. The Felixa prior encodes a base rate of 5%. The Jeffreys prior $\mathrm{Beta}(0.5, 0.5)$ is the standard objective choice, and the Laplace prior $\mathrm{Beta}(1,1)$ is flat.

| Stretches read $k$ | Evidence weight $n_{\mathrm{eff}}$ | Escalation | Conflict, Felixa prior $(0.2, 3.8)$ | Conflict, Jeffreys $(0.5, 0.5)$ | Conflict, Laplace $(1, 1)$ | Healthy talk |
|---|---|---|---|---|---|---|
| 4 | 3.7 | 7.4% | 8.5% | 29.4% | 45.9% | 82% |
| 6 | 5.3 | 5.3% | 7.3% | 23.7% | 38.8% | 88% |
| 10 | 8.0 | 3.5% | 5.8% | 17.9% | 30.7% | 92% |
| 20 | 12.8 | 1.9% | 4.3% | 12.5% | 22.4% | 96% |
| 40 | 17.4 | 1.0% | 3.5% | 9.7% | 17.8% | 98% |

The flat and Jeffreys priors assume a conversation is as likely to contain an incident as not (Laplace) or as likely to be nearly always calm or nearly always hostile (Jeffreys). Neither describes conversations in general. A conflict forecast of 18% to 46% for a chat with no sign of conflict reads as risk that the chat has not shown. The informative prior of 5% keeps the forecast low and still lets a real incident move it. For escalation, an alternative prior with stay 1.8 and move 0.3 for each other level (a persistence of 0.67) gives 42% at $k = 4$ and 8% at $k = 40$ for a calm chat. The persistence prior of 0.9 gives 7% and 1%.

### 5.2 What the evidence does

The same formulas respond to real conflict. After the chat has been calm for nine stretches, an incident in the latest stretch ($y_k = 1$) gives $a_k = 1.2$ and $b_k = 3.8 + (n_{\mathrm{eff}} - 1) \approx 10.8$ at $k = 10$, and a conflict forecast of about 31%. A chat with an incident in half of its stretches produces a conflict forecast above 90%. In the escalation model, a chat that has climbed through the levels and is at the top produces a high probability of staying there.

### 5.3 Effective memory

The discount $\delta = 0.95$ caps the evidence weight at $1/(1-\delta) = 20$ stretches. A stretch more than 14 steps old counts for less than half a recent one ($0.95^{14} \approx 0.49$). The cap makes the model respond to a change in the chat, such as a conflict that ended and a calm that followed, instead of averaging the whole history. The cost is a floor on certainty: with $\delta < 1$ the posterior can never accumulate more than 20 stretches of evidence, so very long calm chats still keep a small residual probability (Section 5.1, last row).

### 5.4 Ranges widen when evidence is thin

The posterior variance of $\theta$ falls as $a_k + b_k$ grows. A calm chat of four stretches has $a_k + b_k \approx 7.7$ and a wide range, and a calm chat of forty stretches has $a_k + b_k \approx 21$ and a narrower one. The reader sees the uncertainty in the range and does not have to infer it.

## 6. Evaluating the forecast on the chat itself

A forecast that cannot be checked invites trust it has not earned. The page therefore runs a **rolling-origin backtest** on the chat in front of it, for every card.

For each origin $k = k_{\min}+1, \dots, K - H$ the model forecasts from stretches $1,\dots,k$ only, and the stretches $k+1,\dots,k+H$ then show what happened. The outcome $o_k$ is 1 when the card's event occurred and 0 otherwise. With $n$ tests, the **hit rate** counts the origins at which the forecast was on the right side of one half:

$$\mathrm{hit} = \frac{1}{n}\sum_k \mathbb{1}\big[(\hat p_k \ge 0.5) = o_k\big].$$

The benchmark is a **plain guess**: always say whichever answer is more common in this chat,

$$\mathrm{guess} = \frac{\max\left(\sum_k o_k,\ n - \sum_k o_k\right)}{n}.$$

A card whose hit rate is less than two points above the plain guess is marked **Not better than a plain guess**. A calm chat that never produces an incident has a plain guess of 100% and a hit rate of 100%, and the card correctly reports that the model adds nothing there.

The evaluation is walk-forward: no forecast uses a stretch that came after its origin. It is also in-sample for the chat as a whole, because the chat the model forecasts is the chat it is tested on, and it uses few tests (a chat of 300 messages has about 50). It shows whether the model has been following this chat. It does not prove accuracy for conversations in general.

## 7. Research basis

The model combines standard methods. No study tests this exact model on written conversation, and the sources below support its components and set its limits.

**Conjugate Bayesian updating.** The Beta-binomial and Dirichlet-multinomial models are the standard conjugate pairs for probabilities and for rows of a transition matrix (Gelman et al., 2013). Their posteriors are available in closed form, which makes the model transparent: every forecast can be recomputed by hand from counts. The rule of succession (Laplace, 1814) and the Jeffreys prior (Jeffreys, 1946) are the classical answers to "what is the chance of an event that has not yet occurred in $k$ trials". The model replaces both with an informative prior because the base rate of incidents in conversation is low and known to be low. This is the sense in which the prior is a statement about the world and not about the chat.

**Markov models of interaction.** Sequential analysis treats behaviour in interaction as a sequence of states whose transitions can be counted and compared with chance (Gottman & Roy, 1990). State-space methods describe dyadic interaction as moves between states over time (Hollenstein, 2013). Conflict-escalation theory describes an ordered ladder of stages: Glasl's nine stages (1982) and Pruitt and Rubin's five concurrent changes (1986). The four-level Markov chain applies the same logic to the FEM stages: ordered states, counted transitions, and a forecast of movement along the ladder. A first-order chain assumes that the next stretch depends on the current one and not on earlier ones. That is a simplification, and Section 9 states it.

**Discounted evidence.** Giving older data less weight than recent data is the standard Bayesian treatment of a process that drifts. Power priors raise the likelihood of historical data to a power between 0 and 1 (Ibrahim & Chen, 2000), and discounted dynamic models multiply old evidence by a forgetting factor (West & Harrison, 1997). The factor $\delta = 0.95$ puts the effective memory at about 20 stretches. The research on online conversation supports a short memory. Studies find that toxic comments make later toxic comments more likely and that the effect fades within two or three levels of reply, and a study of Twitter conversations finds that the toxicity of a conversation can be predicted from its first ten replies.

**Early signs and the limits of forecasting.** Features of the early part of a conversation predict later derailment into personal attacks, with modest accuracy: about 61.6% in the Conversations Gone Awry study (Zhang et al., 2018) and 66.5% in a follow-up that forecast derailment before it happened, with a false-positive rate of about 44% on Wikipedia and 51% on Reddit (Chang & Danescu-Niculescu-Mizil, 2019). Trolling behaviour depends on the mood and context of the moment more than on a person's history (Cheng et al., 2017). These findings justify three design choices: forecast the chat and never the person, report a range with every probability, and compare the model with a plain guess.

**Evaluation of probability forecasts.** Probability forecasts are judged on calibration (whether events given 30% happen about 30% of the time) and sharpness, and the Brier score and other proper scoring rules reward both (Brier, 1950; Gneiting & Raftery, 2007; Dawid, 1982). Rolling-origin evaluation is the standard way to test a forecast without using the future (Tashman, 2000), and a naive forecast is the standard benchmark that any model has to beat (Hyndman & Athanasopoulos, 2021). The page's backtest follows these conventions with a majority-answer benchmark in place of a naive forecast.

**What the research does not provide.** No source gives a base rate of hostile incidents per stretch for written chats in general. The 5% prior, the persistence of 0.9 and the memory of 20 stretches are therefore modelling choices, stated openly and easy to adjust. Section 5.1 shows how strongly the forecast of a calm chat depends on them.

## 8. Practical basis and implications

**What a forecast means.** Each card says how likely an event is in the next 20 messages given the pattern so far. It is a prompt for attention. A conflict forecast of 30% after an incident in the last stretch means that an incident has just happened and the chat has not yet shown whether it was a one-off.

**Reading the range.** A wide range means the chat has not shown much. A card with a range of 0 to 36% and a forecast of 8% says that the chat is quiet and that the model cannot rule out a later event. A narrow range after many stretches means the pattern has been steady.

**Reading the backtest line.** If a card is not better than a plain guess on its own chat, treat its number as a description of the chat so far and not as a prediction. A chat that never changes gives the model nothing to predict.

**When there is no sign.** A chat with no sign of conflict in any stretch carries a low forecast and the label "No sign of it". A tool that shows risk where nothing is wrong teaches people to distrust it, and the false-alarm studies of early-warning models show how quickly that happens.

**Written reasons.** An optional language-model step reads the last messages and names what in them is likely to matter next, each reason tied to message numbers. It never sets or changes a number, it gives no percentage or advice, and it gives no reason for escalation or conflict when the messages show no hostile wording, tension or pressure. The numbers come only from the model described here.

**By setting.** The stage record drives the forecast, so a setting where trash talk is normal (a game lobby) depends on the banter guard of FEM: banter that FEM does not mark gives the forecast no incident to count. The forecast reads the loud stage record. A close pair in which a long silence is part of the pattern shows that silence on the quiet track of FEM, and the quiet track is not an input to the forecast.

**Early warning with a light touch.** Forecasts of escalation and conflict suit a light, private, reversible response such as a check-in or a pause. They do not justify a sanction, because the early-warning literature shows both modest accuracy and a high rate of false alarms.

## 9. Assumptions and scope

**One chat, no pooling.** The model learns only from the chat it forecasts. It needs no data from other chats and cannot be skewed by them. A chat with few stretches leans on its prior and shows a wide range. Pooling across many chats, for example with a hierarchical prior, would sharpen the forecast for short chats and requires a corpus of labelled chats.

**First-order dynamics.** The chain assumes that the next stretch depends on the current level and not on how the chat got there. A chat that has just calmed after a long conflict and a chat that has always been calm both sit at level 0. The discounted conflict forecast separates them by counting recent incidents, and the escalation forecast does not.

**Independent stretches for conflict and healthy talk.** The Beta model treats stretches as independent given the current regime. Incidents cluster in real chats, so the conflict forecast of an exchange in the middle of a fight can understate persistence. The discount partly absorbs this by weighting recent stretches.

**The top level merges S3 and S4.** The chain has four states. At the top level the escalation card reports whether the chat stays there, because no higher state exists.

**Mild signs count as escalation.** The escalation event is "the level goes higher", which includes a move from S0 to S1. One mild stretch in a calm chat raises the escalation forecast more than the conflict forecast. The conflict card is the better guide when only hostile incidents matter.

**Stage errors pass through.** The forecast reads the stage record as given. A missed incident lowers the forecast and a false one raises it. The quality of the forecast cannot exceed the quality of the stage reading.

**Windows.** The model uses fixed stretches of 5 or more messages and measures time in messages, not minutes. A chat in which ten messages arrive in a minute and a chat in which they arrive over a week receive the same treatment.

**Scope.** The model describes written, turn-based conversation among two or more people. Language, culture and platform change what a stage means, and each needs its own profile.

## References

- Brier, G. W. (1950). Verification of forecasts expressed in terms of probability. *Monthly Weather Review*, 78(1), 1–3.
- Chang, J. P., & Danescu-Niculescu-Mizil, C. (2019). Trouble on the horizon: Forecasting the derailment of online conversations as they develop. *EMNLP 2019* (D19-1481).
- Cheng, J., Bernstein, M., Danescu-Niculescu-Mizil, C., & Leskovec, J. (2017). Anyone can become a troll: Causes of trolling behavior in online discussions. *CSCW 2017.*
- Dawid, A. P. (1982). The well-calibrated Bayesian. *Journal of the American Statistical Association*, 77(379), 605–610.
- Gelman, A., Carlin, J. B., Stern, H. S., Dunson, D. B., Vehtari, A., & Rubin, D. B. (2013). *Bayesian Data Analysis* (3rd ed.). CRC Press.
- Glasl, F. (1982). The process of conflict escalation and roles of third parties. In G. B. J. Bomers & R. B. Peterson (Eds.), *Conflict management and industrial relations.* Kluwer-Nijhoff.
- Gneiting, T., & Raftery, A. E. (2007). Strictly proper scoring rules, prediction, and estimation. *Journal of the American Statistical Association*, 102(477), 359–378.
- Gottman, J. M., & Roy, A. K. (1990). *Sequential analysis: A guide for behavioral researchers.* Cambridge University Press.
- Hollenstein, T. (2013). *State space grids: Depicting dynamics across development.* Springer.
- Hyndman, R. J., & Athanasopoulos, G. (2021). *Forecasting: Principles and practice* (3rd ed.). OTexts.
- Ibrahim, J. G., & Chen, M.-H. (2000). Power prior distributions for regression models. *Statistical Science*, 15(1), 46–60.
- Jeffreys, H. (1946). An invariant form for the prior probability in estimation problems. *Proceedings of the Royal Society of London A*, 186, 453–461.
- Laplace, P.-S. (1814). *Essai philosophique sur les probabilités.*
- Pruitt, D. G., & Rubin, J. Z. (1986). *Social conflict: Escalation, stalemate, and settlement.* Random House.
- Saveski, M., Roy, B., & Roy, D. (2021). The structure of toxic conversations on Twitter. *WWW 2021.*
- Tashman, L. J. (2000). Out-of-sample tests of forecasting accuracy: An analysis and review. *International Journal of Forecasting*, 16(4), 437–450.
- West, M., & Harrison, J. (1997). *Bayesian forecasting and dynamic models* (2nd ed.). Springer.
- Zhang, J., Chang, J., Danescu-Niculescu-Mizil, C., Dixon, L., Hua, Y., Thain, N., & Taraborelli, D. (2018). Conversations gone awry: Detecting early signs of conversational failure. *ACL 2018* (P18-1125).
- Further sources named in the text: a 2024 study of toxicity in over a million Reddit responses; the Felixa Escalation Model write-up for the stages S0–S4 and the marks.
