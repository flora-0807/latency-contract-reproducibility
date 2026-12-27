# How the contract controls packet release and resource allocation

The packet model evaluates **one workload at a time** on one bottleneck.
A separate state machine evaluates confirmation from multiple nodes. The
algorithms below specify how to implement these experiments. The scripts
in this repository analyze recorded runs. They do not replay the simulator.

Use [the common settings](../configs/nominal.json) and the condition-specific
JSON files linked below. The [random stream specification](SEEDS.md)
defines the exact draws. Times are in milliseconds and byte counts use
bytes, including fractional remaining service. All time intervals [a,b)
include a and exclude b. A run has an arrival horizon H. An episode starts
at s and ends at e. D is the base critical deadline. G is the largest
deadline among base, additional and elastic packets for the workload.

## Algorithm 1. Contract-driven resource profile selection

**Inputs.** The contract specifies how many streams generate each traffic
class, packet sizes, periods, deadlines, the activation mode, the available
notice, the critical violation target and the elastic delivery floors.
A profile specifies the bottleneck share, scheduler and elastic ingress
ratio. Each scenario uses its own settings. All candidates use the same
60 ms nominal actuation delay. The controller selects profiles offline.
It reuses the accepted pair in the subsequent experiments, including the
tests with a different delay law.

~~~text
For each workload independently
    Generate every combination of
        share in {0.35, 0.65, 0.95}
        scheduler in {fifo, priority}
        ingress ratio in {0.85, 0.90, 1.00}
    Form pairs using the six full-ingress base profiles and all 18 targets.
    For every pair, simulate each of the 12 screening seeds with this pair.
        Use H = 4200, one onset at 600, immediate local confirmation.
        Set e = 3400 for scheduled workloads or 900 for sensing.
        Follow Algorithms 2, 3 and 5, preserving queues across transitions.
        Exclude the pair if any run fails either byte check in Algorithm 5.
        Retain it if every mean critical violation fraction <= 0.008
            and mean on-time elastic fractions >= 0.91 outside episodes
            and >= 0.86 during episodes.
    If there is no retained pair, use the fallback below.
    Rank retained pairs as specified below. Take the first pair.
    Re-evaluate that pair on 400 independent validation seeds
        with the same duration, schedule, service and release rules.
    Record the byte checks in Algorithm 5 for all validation runs.
    Issue a performance certificate if every critical upper bound <= 0.01
        and elastic lower bounds >= 0.90 outside episodes and >= 0.85 inside.
    If certification fails, use the fallback. Do not test a runner-up.
~~~

**Accounting in the released analysis.** The original independent
validation recorded the performance certificate and byte checks
separately. The analysis reports `passed = 1` for screening, independent
validation or fallback validation only when the stage's performance
criteria and both byte checks hold for the group. A single failed
byte check excludes a screening candidate from ranking or sets
`passed = 0` for the affected validation or fallback group. The
analysis rejects validation data for a pair other than the screening
winner.

**Evaluation cohorts.** For each seed calculate the fraction that fails
in each row of the table below. Use packet generation times. Additional
traffic starts at s even if the gate remains closed. Write J for the
exposure interval [s-D,e+max(D,additional deadline)), q for the first
target request and a for its first effective acknowledgment. In the
admission trials q = 540 and a = 600. These intervals describe the
single-episode selection trials.

| Critical endpoint | Population |
| --- | --- |
| base full | All existing critical packets |
| base outside | Existing packets outside [s,e) |
| base before request | Existing packets before q |
| base before effectiveness | Existing packets before a |
| base idle after effectiveness | Existing packets at or after a outside J |
| base exposure | Existing packets in J |
| base control transition | Existing packets in [q,a+60) for sensing, [s-D,s+60) otherwise |
| additional | All additional critical packets |
| joint exposure | Base exposure plus all additional packets |
| joint startup | Existing packets in [s-D,s+60) plus additional packets in [s,s+60) |

For each elastic endpoint, divide bytes in packets completed by their
deadlines by all generated elastic bytes in that cohort. Attribute a
packet to its original generation interval. Suppression and deferral
leave the denominator unchanged. For every endpoint give each run with
a positive denominator equal weight. A zero denominator is undefined.
A required endpoint with no finite observations cannot be evaluated.

**Costs and tie breaking.** A switch is a change to any component of
the active profile. A command with no change costs zero switches. Include
effective transitions during draining in the switch count. Use the
arrival horizon alone for the mean share. Minimize

~~~text
mean time-averaged share + 0.5 × (1 − target ingress ratio)
                         + 0.002 × mean switches per run.
~~~

Break ties in order by fewer changed profile components, lower base
share, lower target share, higher target ingress ratio, base scheduler,
target scheduler and pair ID. Use lexical order for strings, with
`fifo` preceding `priority`. A profile ID such as `q2-priority-g1.00`
uses the one-based share index, scheduler and two-decimal ingress ratio.
Join base and target IDs with `__to__`.

**Independent bounds.** For n finite fractions with mean m and sample
standard deviation s (divisor n-1), calculate one-sided 95% limits
m ± 1.649 s / sqrt(n), clipped to [0,1]. For an all-zero sample set
the upper limit to 1 − 0.05^(1/n). For an all-one sample set the lower
limit to 0.05^(1/n). The boundary rule uses the probability of a
run containing any event to bound its mean fraction. The admission
check requires all endpoints to pass. These bounds differ from the
bootstrap intervals for the reported evaluations.

**Fallback.** If the selected pair is absent, inconsistent or fails a
bound, reject the new request and retain existing traffic on 95%,
critical priority, full ingress. Check this preselected fallback using
the validation seeds in separate 4200 ms runs without episodes. Claim
protection of existing service only if the base full upper bound,
outside elastic lower bound and byte checks pass. For scheduled service
check that the 120 ms notice covers the nominal 60 ms delay. Start
slack is zero. The three workloads passed admission without changing
the start time or degrading the contract.

**Example.** With a 35% base, critical priority in both profiles and
full ingress, a 65% XR target passed the added-traffic screen (0.381%)
but failed the joint startup screen (1.587% versus 0.8%). All ten
surviving XR pairs had a 95% target. The selected 35% to 95% pair
had no joint startup misses in 400 validation runs. Its boundary upper
limit was 1 − 0.05^(1/400), or about 0.746%. The evaluation in
Fig. 3(a) uses fresh seeds and two episodes per run.

## Algorithm 2. Advance preparation and configuration issuance

In the accepted plans the base share is 35%. Periodic control uses a
65% target and critical priority, XR uses a 95% target and critical
priority, and event sensing uses a 95% target and FIFO. Each plan uses
the same scheduler in both profiles and full ingress. Start in the base
profile unless the policy permanently reserves the target.

~~~text
For each scheduled episode [s,e)
    Advance notice arrives at s − 120.
    For advance preparation, issue the target request at q = s − L.
    For reactive control, issue the request at q = s.
    Set the target effect time to q + actual configuration delay.
    For advance preparation, restore the base at e + G.
    For reactive control, restore it at max(q + 60 + 500, e + G + 60).
    Issue the return command 60 before its effect time.
For preregistered sensing
    Request the target once at q = 540.
    Apply it at q + actual configuration delay and retain it.
    Use that one preparation for all subsequent events.
For reactive sensing
    Request the target at each onset, with a 60 ms actuation delay.
    Apply the reactive return rule above for Fig. 3(a).
    Apply the specific return rule below for the reservation comparison.
~~~

G is 16 for periodic control and 1000 for XR and sensing. Return
commands always have a 60 ms delay. Keep the queue and partly served
packets at every profile transition. The following schedules specify the
arrival process, independently of the command and actual effect times.

| Experiment | H | Episodes and timing |
| --- | ---: | --- |
| Fig. 3(a), nominal | 12000 | Periodic [2400,4800), [7440,9840). XR [2880,5640), [7680,10560). Sensing [600,900) plus two 300 ms events at 6839 and 9480 with independent offsets in [-100,100]. L = 60 and delay = 60. |
| [Fig. 3(b)](../configs/variable_delay.json) | 4200 | One onset at 600. Scheduled services end at 3400 and sensing ends at 900. L = 60. The target delay varies over {30,45,60,75,90}. |
| [Timing](../configs/timing.json) | 12000 | Use Fig. 3(a) windows for scheduled traffic with L in {60,90,120}. For sensing vary the first onset to 540 plus the chosen gap (30, 60, 90, 120 or an integer from 20 through 140). Keep the later event rule. Evaluate both fixed 60 and variable target delays. |
| [ACK and timer conditions](../configs/acknowledgment.json) | 4200 | Use the Fig. 3(b) schedule. In a separate tail condition add 120 and 150 to the delay support. |
| [Reservation comparison](../configs/resource_comparison.json) | 12000 | Use Fig. 3(a) sensing windows and a fixed 60 ms delay. Permanent reservation uses the target from time zero. Here reactive ACK restores the base at e + 1000, whereas the Fig. 3(a) reactive controls restore it at e + 1060. |
| [Feedback](../configs/feedback.json) | 12000 | Use the nominal periodic schedule and add the decision in Algorithm 4. |
| [Channel and time resolution](../configs/channel_sensitivity.json) | 4200 | Use the short periodic schedule and the same target delay laws as the timing test. |

## Algorithm 3. Effective-state confirmation and activation gating

An ACK here reports effectiveness. Accepting a command for processing
does not open the gate. The simulator tracks effective time separately
from observation time. A configuration change never erases queued work.

~~~text
At each time t
    Process requests due at t.
    Apply each configuration whose effect is due at t to the bottleneck.
    Process received acknowledgments. Then evaluate timeouts, if enabled.
    At each critical arrival, preserve its generation time and deadline.
        Existing traffic bypasses the new-traffic gate.
        Additional traffic is generated only during its episode.
        A rejected contract records a rejection for each additional arrival.
        For admitted additional traffic, evaluate the selected rule below.
        If closed, discard the offered packet immediately as blocked.
        If open, attempt queue admission under the current effective profile.
~~~

| Release rule | Decision at generation t during the episode |
| --- | --- |
| Nominal proposed policy and gated reactive control | Allow if the corresponding target ACK has arrived and the active profile equals the complete target tuple. The two policies differ in preparation time. |
| Immediate reactive control | Allow from onset, including under a pending request. |
| Fig. 3(b) ACK | Apply the same local active-profile and ACK test as the proposed nominal policy. Observe the effect immediately. |
| Timer | Allow at or after request time plus the timer length. Ignore reports. This comparison changes neither the actual effect nor the reservation. |
| Timing and ACK experiments | Allow after the received report for that episode, subject to the timeout below. A registration report covers all its events. Use the received message in the decision. The simulator tracks physical state separately to measure premature release. |
| Reservation comparison | Preregistration and reactive ACK use target confirmation. Permanent reservation starts confirmed. The two-phase rule also checks the ingress version and commit acknowledgment. |
| Delivery feedback | Once the scheduled target is confirmed, keep traffic admitted during the upgrade and after the share changes. |
| Channel sensitivity | Release after actual target effectiveness, with immediate local confirmation. |

For scheduled services the first eligible time with an immediate ACK
is max(s, q + delay). In the short experiment, for example, q = 540,
s = 600 and a 90 ms delay leaves the gate closed until 630. A packet
generated at 600 is lost at the gate, with no subsequent retransmission.
A 90 ms timer also opens at 630, including when the target was ready
earlier. Gate eligibility concerns release. The queue and service budget
still determine whether an admitted packet reaches its deadline.

### Delayed, lost and repeated reports

For the packet-level ACK experiments, let d be the observation delay in
the policy name (0, 5, 15 or 30), or the jitter sample. Draw d once per
target action. The effective target sends its first report at effect
time. For each attempt j = 0, 1, 2, determine loss from the rule in
[SEEDS.md](SEEDS.md). Use zero loss unless the policy specifies 1% or
5%. The first successful observation occurs at effect + d + 20j.
Retries repeat the report without reinstalling the configuration or
consuming modeled data capacity. When all attempts fail there is no
observation. A report at q + 120 is processed before the timeout. An
episode without a received report at that point stays closed, even if a
report arrives later. For registration, mark all episodes that depend on
the timed-out request. Timer controls do not use this timeout.

The calibration sample consists of 400 delays per workload. Sort them
and take the order statistic with one-based rank ceil(np) at p = 0.95
and 0.99. Both ranks give 90 ms for each workload. The identical
timers are represented by one policy. The 60 ms timer is a separate
comparison. Apply the previously chosen timers unchanged in the tail test.

### Two-phase reservation control

The initial ingress version is v17. Issue a prepare command at 540 and
install v18 at 600. Stage a ready response only if its version equals
the requested target. At the commit instant, change the ingress stamp
if the target has been staged. Require a matching active ingress stamp
and a commit ACK before release. The formal matched control processes
readiness and commit at 600 before arrivals, with no extra delay or
commit loss. A missing commit ACK would leave the gate closed and log
a timeout at request + 160. The additional commit command and ACK cost
two messages and 224 modeled bytes. This is a one-bottleneck test.

### Separate distributed confirmation test

The state machine evaluates received reports and does not forward packets.
It retains at most one report per required node. Each report carries
node, scope, version, sequence, status, absolute lease expiry, physical
event time and arrival time.

~~~text
On receiving a report
    Ignore an unknown node or a scope mismatch.
    Ignore sequences <= that node's latest accepted sequence.
    Otherwise store the new report, including a revocation or other version.
At a release probe t, after processing reports arriving at t
    Require a report for every required node.
    For each, require effective status, target version, correct scope,
        arrival <= t and absolute lease expiry > t.
    Open if all tests pass. Close otherwise.
~~~

The ten deterministic cases start with an empty cache. Unless varied,
the RAN, transport and UPF report v18 with sequence 1 at 2, 3 and
4 ms, and the lease expires at 80 ms. The variants delay the UPF
report to 10, duplicate it at 6, substitute v17, give it a wrong scope,
omit it, supersede it by v19 at 6 before replaying sequence 1 at 9,
revoke at 5 with arrival at 5 or 9, or deliver it at 85 after expiry.
A physical revocation at 5 observed at 9 leaves permission unchanged
over [5,9). The controller cannot observe that interval from its cache.

In the node-count experiment, each required node has up to three
command/report attempts, starting at 0, 20 and 40. Stop attempts to
that node at the first non-lost report. Charge one 96-byte command and
one 128-byte report per attempt, including losses. Sort received reports
by (arrival, node). Use the first instant at which all reports pass the
test. On a missing completion or one after 100 ms, record a timeout,
leave completion missing and use 100 ms as blocking time. Control-link
serialization and CPU delay are outside this model. There is no packet
release event in this scaling experiment.

## Algorithm 4. Delivery-feedback-driven adaptation

Both policies monitor periodic control. Multiply every generated
capacity value from 3000 ms onward by 0.55 **after** applying the normal
capacity floor. Monitoring begins during the first episode, including
the interval preceding the capacity change. The fixed policy observes
and logs the same quantities but never acts on them.

~~~text
After applying normal profile events at t
    If an upgrade is due, apply 95% with priority and full ingress.
        Record immediate local acknowledgment and clear the pending action.
    Continue only during an active episode at multiples of 100 ms.
    Select all critical packets with generation in [t−200,t)
        and absolute deadline <= t, including blocked packets.
    If fewer than 80 are eligible, skip this check.
    Compute the fraction whose outcome is not success.
    Log the observation.
    If fixed mode or fraction <= 0.02, stop this check.
    If t is less than 300 ms after the latest request decision,
        or an upgrade is pending, or escalation is complete, stop.
    If this episode already used its upgrade decision
        Flag renegotiation once if a full 200 ms window has elapsed
            since the upgrade took effect.
        Stop this check.
    Record the episode and the decision time.
    If t + 60 >= e or the target is already at the highest level
        Flag renegotiation and retain the existing service.
    Otherwise schedule one upgrade at t + 60.
~~~

Count an unfinished packet due exactly at the check as unsuccessful,
even if the expiry pass has yet to run. The monitor uses the original
generation window and may include existing traffic generated before
onset. The 2% action threshold differs from the 1% delivery target.
The resource change keeps all deadlines, prior outcomes and the
scheduled return to the base profile. A flag requests further negotiation
without changing the simulated traffic contract.

For example, with seed 51001 at 3100 ms the controller observed four
failures in 157 eligible packets and requested the upgrade. Local
confirmation followed at 3160. The check at 3500 found nine failures
in 157 packets and raised the flag. Full-run comparisons include all
paired seeds, including those with an upgrade before 3000.

For the optional recovery measure, consider eligible checks from 3200
until the end of the first episode. Recovery time is the time of the
second of two consecutive readings at or below 1%, minus 3000. If
there is no such pair, leave recovery time missing and use the episode
end minus 3000 for restricted recovery time.

## Algorithm 5. Slotted simulation and measurements

Generate capacity in advance using [SEEDS.md](SEEDS.md). The chain
starts high. At each later millisecond sample the next state from the
previous state's transition row. In high, medium, low order the nominal
capacities are 1200, 700 and 350 bytes/ms. Perturb each by an independent
lognormal multiplier with log mean −0.06²/2 and log standard deviation
0.06. Apply a floor of 50 bytes/ms. Unless specified otherwise, the
physical service step is 1 ms. Use floating-point byte balances.

### Arrival rules

Each stream emits one packet when absolute time modulo its period equals
its phase. Each row below gives **count × size in bytes / period in ms**.
The two base streams run throughout the arrival horizon, including
episodes, with phases 0 and 1. Additional critical packets are offered
during [s,e) only. Scheduled additional streams start at phase 2.
Sensing additional phases are 0, 1, 2, 3, 0. Elastic phases start at
zero and increase by one per stream. The elastic count inside an episode
is the total active count. For simultaneous arrivals use increasing
stream index within each class. The XR workload measures individual
packets, with no frame assembly.

| Workload | Existing | Additional | Critical deadline | Elastic outside / inside | Elastic deadline |
| --- | --- | --- | ---: | --- | ---: |
| Periodic control | 2 × 512 / 10 | 6 × 512 / 10 | 6 | 2 × 640 / 10 or 5 × 640 / 10 | 16 |
| XR | 2 × 1200 / 16 | 3 × 1200 / 16 | 12 | 1 × 1200 / 16 or 4 × 1200 / 16 | 1000 |
| Sensing | 2 × 256 / 20 | 5 × 512 / 4 | 10 | 2 × 1000 / 20 in both intervals | 1000 |

### Slot order and buffers

Start empty, with a shared 524288-byte bottleneck queue and a separate
524288-byte FIFO source buffer for deferred elastic traffic. Set source
credit to zero. Each offered packet's absolute deadline is its original
generation time plus its class deadline. Critical traffic bypasses the
source buffer.

~~~text
For t = 0 through H + G + 1
    Process configuration effects, ACKs, timeouts and monitoring as above.
    Remove source packets expiring at or before t.
    Remove incomplete network packets with deadline <= t.
        Charge their remaining bytes to expired service demand.
    If t < H
        Generate existing critical traffic.
        Generate additional critical traffic and check the gate.
        Generate elastic traffic and apply the ingress rule below.
    Release eligible deferred elastic traffic.
    Compute budget = current profile share × perturbed capacity at t.
    If priority is active, put critical packets before elastic ones,
        preserving enqueue order within each class.
    While budget exceeds 1e−9 bytes and the queue has packets
        Serve min(budget, remaining bytes in the head packet).
        Decrease budget, remaining packet size and queue occupancy.
        On completion within tolerance, record completion at t + 1.
        Continue immediately with the next packet if budget remains.
    If t < H, accumulate the share, budget before service and used bytes.
    Discard unused budget. Retain incomplete packets.
At H + G + 2, expire any residual packets and finalize all outcomes.
~~~

At each network enqueue, drop the arriving packet if its full size plus
the current remaining queued bytes would exceed the byte limit. Never
evict older packets to make space. Apply the same admission test to the
deferred source buffer. Ties with a deadline count as success if the
packet completed by that boundary. Expiration, overflow, activation
blocking and admission rejection all count as critical failures. Packet
latency spans generation to completion and includes any source waiting.
Processing and propagation delays are excluded.

**Elastic ingress during profile screening.** Under full ingress or
outside episodes, enqueue elastic arrivals immediately. With restricted
ingress during an episode, use the active ratio g.

- XR admits an elastic packet when its [retention draw](SEEDS.md) is at
  most g and suppresses it otherwise.
- For periodic control and sensing, defer the packet to the source FIFO.
  On every slot with a nonempty source buffer, add g times the active
  nominal elastic bytes/ms (stream count × size / period) to the credit.
  Outside episodes set g to 1 and use the outside stream count. Cap
  credit at twice the in-episode stream count times the packet size.
  Release whole head packets in FIFO order while credit plus 1e−9
  covers their size. Deduct the full size and retain original deadlines.
  Retain unused credit across slots, with no accrual on an empty buffer.

All selected target profiles use full ingress. For each admission run,
compute both absolute residuals after draining and final expiry. Use the
tolerances in the `admission` object of [nominal.json](../configs/nominal.json).

~~~text
Source:     |potential − (released + expired + suppressed)| <= 1e−6 bytes
Bottleneck: |offered − (loss + served + expired remaining)| <= 1e−5 bytes
~~~

The source balance covers elastic traffic, with source-buffer overflow
included in expired bytes. The bottleneck balance covers critical and
elastic traffic offered to the queue. Count overflow as loss, partial
transmissions as service and only the unserved remainder as expired.

**Sensitivity runs.** Change the low-state probability row from
(0.035,0.165,0.800) to (0.005,0.025,0.970) for the persistent channel.
Use matched channel draws. For each service resolution divide the
millisecond budget equally among 1, 2 or 4 service steps. At step k
(one-based), record completion at t + k / steps. Keep controller events,
arrivals, expirations and channel updates at integer milliseconds. Count
low-state visits as contiguous stretches clipped to [600,3400), including
stretches crossing either endpoint. The low-state queue increment sums
post-service minus pre-expiry queue bytes for those slots.

### Measurements

1. **Startup.** Pool existing packets generated in [s−D,s+60) and
   additional packets offered in [s,s+60) over all episodes in a run.
   Divide critical failures in this union by all its offered packets.
   Keep windows fixed when a gate opens late. For episode compliance,
   compute the analogous fraction separately per episode and count
   fractions strictly below 0.01.
2. **Full run.** Divide failures among all critical packets generated
   in [0,H) by all such packets. Resolve their outcomes through draining.
   A packet that failed at generation retains its place in the denominator.
3. **Blocking and premature release.** Divide added packets discarded
   by the activation gate, or added packets allowed through strictly
   before the corresponding actual effect, by all added packets offered
   over [0,H). Subsequent queue loss does not erase a release decision.
4. **Resource use.** For t in [0,H), with share r(t) and capacity C(t),
   mean share = sum r(t) / H and allocated bytes = sum r(t) C(t).
   Served bytes sum actual byte decrements during this same interval,
   including service to packets that later expire. For each run, compute
   utilization (%) = 100 × served bytes / allocated bytes over [0,H).
   Exclude drain service from this ratio. Average the percentages with
   equal weight per run. For a paired contrast, subtract the reference
   percentage within each seed before averaging the differences in
   percentage points. Idle reservation area accumulates
   max(0,r(t)−base share) outside active episodes.
   On-time elastic delivery counts full sizes of packets completed by
   their deadlines, including those completed in the drain.
5. **Aggregation.** Give each eligible run equal weight when averaging
   fractions. A pooled packet fraction weights each run by its denominator.
   Preserve missing values for empty conditional cohorts. Use the paired
   and one-sided procedures in [SEEDS.md](SEEDS.md) at the run level.
