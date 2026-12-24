# Random inputs, matched comparisons and uncertainty

## Seed partitions

Each range includes both endpoints. Use each consecutive integer once per
listed combination. Workloads are separate simulations. A seed identifies
an input realization within a design. Reusing it for several conditions
does not create additional independent observations.

| Study | Inclusive IDs | Seeds per condition | Assignment |
| --- | --- | ---: | --- |
| Profile screening | 14001–14012 | 12 | Each of 108 profile pairs for each workload |
| Independent profile validation | 14101–14500 | 400 | Selected pair and a separate no-episode fallback check per workload |
| Fig. 3(a) and reactive ACK | 15001–15400 | 400 | Nominal proposed and immediate reactive policies, plus the gated reactive comparison |
| Fig. 3(b) | 17501–17900 | 400 | Immediate ACK and fixed 90 ms timer |
| Timer calibration | 29001–29400 | 400 | One sampled target delay per workload and seed |
| Scheduled timing | 30001–30400 | 400 | Two workloads × two delay laws × three command leads |
| Registration timing | 31001–31100 | 100 | Event sensing × two delay laws × five first-event timing rules |
| ACK observation, main conditions | 30001–30400 | 400 | Three workloads × five policies |
| ACK sensitivity and tail | 31001–31100 | 100 | Three workloads × seven sensitivity policies and three tail policies |
| Sensing reservation | 270001–270400 | 400 | Four policies with common event times and channel |
| Distributed confirmation | 272001–272100 | 100 | Four node counts × three loss probabilities. Ten deterministic cases use no RNG. |
| Periodic-control feedback | 51001–51400 | 400 | Fixed and adaptive monitoring on the same impaired trace |
| Channel and service resolution | 61001–61100 | 100 | Two channels × two delay laws × three subdivisions |

The feedback calibration seeds 50101–50108 are separate from the
feedback evaluation. The 2% action threshold is a specified control
parameter. The screening, validation and timer calibration observations
are excluded from final performance estimates.

## Stream derivation

The following literal keys reproduce the input streams. They are part of
the random-number specification. Decimal integers have no leading zeros.
Use the exact lower-case workload labels `periodic_control`, `xr_frame` and
`event_sensing`. For a tuple of fields let **K** be the unsigned integer
represented by the first 16 hexadecimal digits of the SHA-256 digest of
the UTF-8 fields joined by the single character `|`, without a trailing
separator or newline. Use no process-dependent hash function. Define
**U** = K / 2^64. Episode and attempt indices start at zero.

### Capacity

1. Initialize a fresh NumPy `RandomState` (MT19937) using the low 32 bits
   of K(`v3-capacity`, seed). Generate **N = H + G + 100** entries, where
   H is the arrival duration and G the largest configured packet deadline
   in milliseconds. The extra entries matter because all state draws
   precede the capacity perturbations. Use G = 16 for periodic control
   and G = 1000 for XR and sensing.
2. Initialize the state at t = 0 to high. In order high, medium, low, use the corresponding
   probability row from [nominal.json](../configs/nominal.json). For each
   remaining state use a single categorical draw equivalent to NumPy
   `RandomState.choice(3, p=row)`. The resolution test explicitly compares
   N−1 uniform samples with the cumulative thresholds. The original row
   and the persistent row use the same uniform samples. Only the
   transition probabilities out of the low state change.
3. From the **same** stream after those N−1 draws, generate N normal
   deviates with mean −0.06²/2 and standard deviation 0.06. Multiply
   the state-specific capacity by the exponential of the corresponding
   deviate and apply the 50 bytes/ms floor. For the feedback study,
   multiply the resulting trace by 0.55 from t = 3000 onward, including
   the drain. Compute with binary64 values.

For the nominal 12000 ms periodic-control run with seed 15001 the
initializer is 3983725052. The first three capacities in bytes/ms are
approximately 1312.516676, 1199.753516 and 1218.742831.

### Arrival schedules and ingress

Periods and phases are deterministic. See [Algorithm 5](PSEUDOCODE.md)
for the class definitions. For the 12000 ms sensing schedule initialize
a separate NumPy `RandomState` with the low 32 bits of
K(`v3-events`, seed). Generate three ordered integer offsets with
`randint(-100, 101)`. The first offset is consumed even though the first
window is subsequently replaced. The second and third offsets apply to
anchors 6839 and 9480. The former comes from truncating the binary64
product 0.57 × 12000 toward zero. Each event lasts 300 ms.

For seed 15001 the event initializer is 1602554610 and the three draws
are 94, 64 and 79. The nominal starts are therefore 600, 6903 and 9559.
In the registration timing test, keep the last two starts and replace
the first with 540 plus the assigned gap. The random gap is
20 + K(`revision-event-lead`, seed) mod 121. Short 4200 ms experiments
use the single onset at 600 and require no sensing offset.

For candidate XR profiles with restricted elastic ingress the retention
draw for stream j, at integer slot t, is
(K(`round3-elastic-retain`, seed, t, j) mod 1000000) / 1000000.
Keep the packet when this value is at most the ingress ratio. Periodic
control and sensing use deterministic source deferral under restriction.

### Configuration delays and ACKs

A target request uses role `scheduled` and the zero-based episode index
for a planned start, or role `registration` and index −1 for the single
registration action. Use the signed decimal string `-1` in the latter
key. For a support of length M, take the zero-based element at

~~~text
K("round11-upshift-delay", workload, seed, role, index) mod M.
~~~

Quotes delimit string values and are not hashed. Use the ordered support
[30,45,60,75,90] ms, expanded to [30,45,60,75,90,120,150] for the tail
test. The fixed condition substitutes 60. Return commands use the
nominal 60 ms delay. For seed 17501 in Fig. 3(b), periodic control, XR
and sensing have target delays 45, 90 and 75 ms. For timer calibration
use index 0 or −1 according to role, on the calibration partition only.

For uniform ACK jitter, use K(`revision-ack-jitter`, workload, seed,
index) mod 31 milliseconds. For loss probability p and attempt j,
the report is lost if U(`revision-ack-drop`, workload, seed, index, j)
is less than p. Attempts occur 20 ms apart, with at most two retries.
The same draw is compared against each tested loss threshold. The
controller processes ACK arrivals before checking the 120 ms timeout.

For the distributed scaling study, node i has the literal name
`node_i`, replacing i with its decimal index from zero. For each node and
attempt j, select delay entry floor(5 × U(`delay`, seed, node, j)) from
[1,3,5,10,15] ms. Compare U(`loss`, seed, node, j) with the loss
probability. Loss of one node's report never consumes a random number
belonging to another node. This study uses its own 100 ms timeout.

## Pairing and trace checks

- Within a workload, match by seed after selecting the experiment and
  condition. Verify a one-to-one mapping. Compare Fig. 3(a) policies on
  shared arrivals and capacity. Preparation can change resource timing.
  For Fig. 3(b) and comparisons between release rules also hold the
  request, effect and resource schedules fixed.
- Changing the delay law holds scheduled traffic, capacity and lead fixed.
  Changing only the lead under a given delay law preserves the actual
  delay draws. Varying the registration gap deliberately changes the
  first event. Use the same gap rule to isolate a change in delay law.
- Match the feedback policies within a capacity realization. Match
  resolution steps within a channel, delay law and seed. Across channel
  laws, pair on underlying draws even though capacities differ.
- Never pair the panels of Fig. 3 or combine their denominators. In
  particular, shared IDs in the long timing studies and short ACK
  studies do not make their windows, capacity traces or effects identical.
  Do not pool three workloads as if measured in one joint network.

**Fig. 3 trace checks.** To reconstruct a Fig. 3(a) trace fingerprint,
hash the full capacity vector as contiguous little-endian binary64 bytes
using SHA-256 and encode the digest as lower-case hex. Serialize the
object with keys `scenario` (workload), `seed` (integer), `duration`
(integer H), `windows` (ordered pairs of start and end), `traffic`
(the workload's exact object in `nominal.json`) and `capacity_sha`
(the digest). Hash its UTF-8 JSON with sorted keys, Python's default
separators and no newline. For Fig. 3(b) concatenate that hex digest
and the hex digest of the following similarly serialized event list.
Hash the concatenated ASCII string once more. Use the up event followed
by the down event for scheduled service and just the up event for
registration. Each event includes these keys.

| Key | Value |
| --- | --- |
| `direction`, `episode_id` | `up` or `down`, and the integer index as above |
| `request_ms`, `nominal_effective_ms` | Request time and request time plus 60 |
| `actual_effective_ms`, `observed_ack_ms` | Actual effect time, repeated for immediate ACK |
| `actual_action_delay_ms`, `ack_observation_delay_ms` | Actual delay and zero |

All event times in this fingerprint are integers. The XR return at
4400 ms occurs during drain. Fingerprints can be sensitive to the
floating-point implementation of transcendental functions. Validate the
counts and timing as well as the digest when porting the model.

## Bootstrap and one-sided inference

Use NumPy `default_rng` (PCG64) for resampling. These streams are
separate from the MT19937 streams for simulation. Use ascending integer
seed order. For n eligible runs, generate a B-by-n matrix of integer
indices uniformly from 0 through n−1 with replacement, in row-major
order. Calculate the mean for each row. The pointwise 95% confidence
interval uses the 0.025 and 0.975 quantiles with linear interpolation.
For a contrast, form differences **within seeds first** and resample
those differences. Subtract in the indicated direction. Reversing the
sign also reverses the endpoints. Convert fractions to percentage
points after subtraction. For delivery gains, subtract the comparator's
on-time fraction from the tested policy's on-time fraction.

| Key in [statistics.json](../configs/statistics.json) | Stream seed | B | Index use |
| --- | ---: | ---: | --- |
| `fig3` | 60721 | 4000 | A single 400-column index matrix is shared across plotted groups and their matched contrasts. Within a group retain every packet and episode of each sampled run. |
| `timing` | 20261207 | 3000 | For individual timing and ACK arms, generate one matrix per group in lexical (block, workload, condition, arm) order. Reuse it across the group's unconditional endpoints. |
| `timing_contrasts` | 82741 | 3000 | Reset for each reported paired delay-law, lead-time or ACK-versus-timer contrast. Use 100 columns for registration and other small samples, 400 for the main samples. |
| `reservation` | 20261207 | 10000 | Share one 400-column matrix across sensing policies and paired contrasts with preregistration. |
| `state` | 20261208 | 10000 | Share one 100-column matrix across node counts, loss settings and outcomes. Use time to confirmation or timeout for the time endpoint. |
| `feedback` | 20261207 | 5000 | One stream, three consecutive 400-column matrices for fixed full-run risk, adaptive full-run risk, then their paired contrast. For a reported reduction use fixed minus adaptive. |
| `sensitivity` | 60721 | 4000 | Reset the stream for each service-step or channel estimate and contrast. Compare persistent minus original on matched seeds. |

A run with a zero denominator has no conditional rate. Retain it in
unconditional statistics, count it separately for the conditional
endpoint and use only positive-denominator runs for that endpoint.
The primary estimates average run fractions. The packet-weighted
estimate divides the sum of failures by the sum offered. These can
differ when exposure varies by seed.

For a one-sided bootstrap upper limit use the 0.95 quantile. For n
independent runs with no observed events, the one-sided 95% upper limit
for the probability of any event in a run is 1 − 0.05^(1/n). This also
bounds the mean failure fraction. A bootstrap interval concentrated at
zero alone does not establish zero underlying risk.

For the additional bounded-mean check of nominal contract-driven startup
and full-run fractions x_i, solve

~~~text
sum_i log(1 + U − x_i) = log(20),     0 <= U <= 1.
~~~

Return 1 when the left side at 1 is below log(20). This inverts a
nonnegative product with expectation at most one under independent
runs with mean at least U. The check does not assume independent
packets. For k runs with any miss, the corresponding exact binomial
upper bound on the run-event probability is the 0.95 quantile of
Beta(k+1,n−k), or 1 for k = n. Admission uses the separate one-sided
validation rule in [Algorithm 1](PSEUDOCODE.md).
