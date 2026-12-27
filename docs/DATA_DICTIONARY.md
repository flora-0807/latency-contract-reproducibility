# Data dictionary

## Figure 3 and the reactive control with confirmation

`data/fig3/runs.csv` contains 4,800 policy runs. Each panel has three workloads, two policies and 400 seeds. `data/fig3/reactive_ack.csv` adds 1,200 runs on the same panel (a) traces, with the reactive resource schedule and confirmation before release. Only the first table supplies the figure. The tables use the following identical schema. Timestamps are absolute and start at zero. A count includes the complete arrival horizon unless marked as a startup count.

| Field | Type and unit | Meaning |
|---|---|---|
| `run_id` | text | Unique key formed from panel, scenario, method and seed. Use it to join the episode table. |
| `panel` | text | `a` for fixed delay, `b` for variable delay. |
| `scenario` | text | One of `periodic_control`, `xr_frame` (an XR-inspired packet workload) and `event_sensing`. |
| `method` | text | `compiler` uses advance preparation and ACK gating. `unsafe_reactive` requests at onset and releases immediately. `always_wait` requests at onset and waits for confirmation. Under shared advance preparation, `ack_gated_activation` uses the observed effective state and `timer_based_activation_p95` uses a fixed 90 ms timer. The latter is a stored policy identifier. The independent timer calibration is a separate experiment. |
| `seed` | integer | External trajectory index. Pair within a panel and scenario on this value. |
| `trace_hash` | SHA-256 text | Digest of shared traffic, episode times and channel inputs. Panel (b) also includes the configuration delay trace. Used to verify pairing. |
| `duration_ms` | integer ms | Arrival horizon T, excluding queue draining. |
| `delay_ms` | integer ms | Realized preparation command to target activation delay. Constant within a run in these panels. |
| `switches` | integer | Number of effective profile changes including returns during drain. |
| `target_ms` | integer ms | Time in the target profile during [0,T). |
| `startup_failed`, `startup_offered` | integer packets | Misses and offers in the pooled startup cohorts, including both existing and added critical packets. Their ratio is the panel (a) outcome. |
| `blocked_new`, `offered_new` | integer packets | Added critical packets discarded at generation and total added demand. Their ratio is the panel (b) outcome. The two figure panels have no admission rejection of the selected workloads. |
| `early_release` | integer packets | Added packets passed by the gate before physical effectiveness. Divide by `offered_new` for the premature-release fraction. |
| `hard_failed`, `hard_offered` | integer packets | Deadline failures and offered packets across all critical traffic, including the startup cohorts. |
| `base_failed`, `base_offered` | integer packets | Full-run failures and offers restricted to existing critical traffic. |
| `added_failed` | integer packets | Full-run failures of additional critical traffic, with denominator `offered_new`. |
| `elastic_delivered_bytes`, `elastic_offered_bytes` | integer bytes | Complete elastic payload delivered by its deadline and total elastic payload generated. Success is assessed through drain. Their ratio is the on-time elastic delivery fraction. |
| `resource_share` | real fraction | Sum of active shares over 1 ms arrival slots divided by T. |
| `allocated_bytes` | real bytes | Sum over arrival slots of active share times actual perturbed capacity in that slot. |
| `served_bytes` | real bytes | Total transmission service on all packets within [0,T), including partial service on unfinished or subsequently expired packets. Drain service is excluded. |

`data/fig3/episodes.csv` has 10,800 rows, one per (run_id, episode), including the extra reactive policy. Use the run table for the workload, policy and seed. Counts are for a single episode. All intervals are left-closed and right-open.

| Field | Type and unit | Meaning |
|---|---|---|
| `run_id`, `episode` | text, integer | Parent run key and zero-based episode index in time order. |
| `start_ms`, `end_ms` | integer ms | Beginning and exclusive end of the additional traffic episode. |
| `request_ms`, `effect_ms`, `ack_ms` | integer ms | Actual request, target effectiveness and local confirmation. For preregistration, one request applies to all events. |
| `release_ms` | integer ms | Earliest time the rule permits a newly generated packet in this episode, even when no packet is generated at that instant. |
| `return_ms` | nullable integer ms | Effective return to the base profile, including a possible return after arrivals stop. Blank for the standing reservation. |
| `startup_failed`, `startup_offered` | integer packets | Combined misses and demand. Existing critical packets enter if generated in [start − base deadline, start + 60 ms). Added packets enter if generated in [start, start + 60 ms). |
| `startup_base_failed`, `startup_base_offered` | integer packets | Same counts restricted to existing critical traffic. |
| `startup_blocked`, `startup_expired`, `startup_overflow` | integer packets | Disjoint causes of startup failure, respectively gate discard, deadline expiry after enqueueing and queue overflow. |
| `longest_low_ms` | integer ms | Longest consecutive sequence of low channel states inside the first 60 ms from onset. |

The run-level startup rate pools episode counts before division. A zero-miss episode gives zero even if the same run has failures elsewhere. For a run with 20 startup packets in each of two episodes, a single miss gives a 2.5% run rate.

## Offline admission

`data/calibration/admission.csv` contains 6,288 rows reconstructed by deterministic evaluation of the fixed design. All 324 candidate summaries, three independent validation summaries and three base-only fallback summaries were checked against the retained aggregate evidence. The run records are reconstructions, not additional independent observations. Each simulated arrival period lasts 4,200 ms.

| Field | Type and unit | Meaning |
|---|---|---|
| `stage` | text | `screen` (108 profile pairs × 12 seeds per workload), `validate` (selected pair × 400 new seeds per workload) or `fallback` (static base check, 400 seeds per workload). |
| `scenario`, `seed` | text, integer | Workload and external trajectory ID. Candidate pairs within a workload share screening inputs. |
| `run_id` | text | Unique admission-stage record identifier. |
| `base_profile`, `target_profile` | text | Profile labels combine allocation (`q1` = 35%, `q2` = 65%, `q3` = 95%), scheduler (`fifo` or critical `priority`) and elastic ingress ratio (`g0.85`, `g0.90`, `g1.00`). The fallback has no target profile. |
| `resource_share`, `switches` | real fraction, integer | Arrival-period mean share and effective changes through drain. |
| `elastic_outside_delivered`, `elastic_outside_offered` | integer bytes | On-time complete elastic payload and generated payload outside traffic episodes. |
| `elastic_inside_delivered`, `elastic_inside_offered` | nullable integer bytes | Same counts for traffic generated during episodes, including offered demand subject to ingress control. |

The following counters cover traffic generated during [0,H), with H = 4,200 ms. Each run ends after queue draining and final expiry processing. Byte counts can be fractional when a packet receives partial service.

| Field | Type and unit | Meaning |
|---|---|---|
| `elastic_potential_bytes` | real bytes | Elastic demand generated in [0,H) before ingress decisions. |
| `elastic_released_bytes` | real bytes | Elastic payload submitted to the bottleneck through the end of the drain, including deferred releases and packets subsequently dropped at enqueue. |
| `elastic_expired_bytes` | real bytes | Elastic payload lost to source-buffer overflow or source expiry, including any residual payload discarded at final cleanup. |
| `elastic_suppressed_bytes` | real bytes | Elastic payload suppressed by the ingress rule at generation in [0,H). |
| `network_offered_bytes` | real bytes | Critical and elastic payload presented to the bottleneck through the end of the drain, including enqueue losses. Packets blocked before enqueue are excluded. |
| `network_loss_bytes` | real bytes | Full packet sizes discarded on bottleneck overflow through the end of the drain. |
| `network_served_bytes` | real bytes | Service delivered by the bottleneck through the end of the drain, including partial transmissions of packets that later expire. |
| `network_expired_remaining_bytes` | real bytes | Unserved portions of queued packets at expiry, including residual bytes discarded at final cleanup. |

The following stems each have an `_offered` column (denominator) and a `_failed` column (numerator), both integer packet counts. Cohorts overlap. Do not add their counts across stems. In the base-only check, all fields tied to an episode or configuration transition are blank, including inside-episode elastic counts. Only `base_full` is evaluated for critical traffic. When an offered count is zero, its rate is undefined.

Let s and e denote episode start and exclusive end, D the critical deadline of the workload, r the first preparation request and a the first confirmation time, all in ms. The exposure interval is [s − D, e + D).

| Stem | Population selected by generation time |
|---|---|
| `base_full` | Existing critical traffic over the entire arrival period. |
| `base_outside` | Existing critical traffic outside [s,e). |
| `base_pre_registration` | Existing critical traffic before r, including scheduled services. |
| `base_pre_effective` | Existing critical traffic before a. |
| `base_post_effective_idle` | Existing critical traffic from a onward, outside the exposure interval. |
| `base_exposure` | Existing critical traffic in the exposure interval. |
| `control_transition_base` | Existing critical traffic in [r, a + 60) for preregistration, or [s − D, s + 60) for scheduled services. |
| `added` | All additional critical traffic. |
| `all_exposure` | Existing traffic in the exposure interval plus all additional critical traffic. |
| `transition_all` | Existing traffic in [s − D, s + 60) plus added traffic in [s, s + 60). |

## Timing, resource, observation, delivery and sensitivity studies

The file names below are relative to `data/`. CSV headers use ASCII. Blank values are missing, undefined or inapplicable as specified below. There are no zero substitutions for undefined fractions. Counts are nonnegative integers. Times use milliseconds, with the origin at the start of a run. Endpoints of time intervals are exclusive on the right. The integer `seed` identifies the exogenous realization within a design. The string `run_id` is the unique primary key of a run table. Episode numbers, message attempts and event indices start at zero.

### Shared packet fields

These apply to `timing/runs.csv` (5,800), `acknowledgment/runs.csv` (9,000), `resources/runs.csv` (1,600), `feedback/runs.csv` (800) and `sensitivity/runs.csv` (1,200). Each record represents a whole simulation, including its unsuccessful outcomes. Use the full combination of study, scenario, condition, policy and seed. In the resolution study also distinguish channel, delay mode and time step.

| Column(s) | Type and unit | Interpretation |
|---|---|---|
| `scenario`, `method` | strings | Workload (`periodic_control`, `xr_frame`, `event_sensing`) and evaluated policy. The XR label denotes packet traffic. Policies are defined below. |
| `duration_ms` | integer, ms | Arrival horizon H, excluding any subsequent drain. |
| `hard_offered`, `hard_failed` | counts, packets | All critical packets generated during [0, H) and the subset that failed. A failure includes blocking at generation, rejection, overflow or incomplete service by the original deadline. The full-run rate is the second count divided by the first. |
| `base_offered`, `base_failed` | counts, packets | Same full-run measures for existing critical flows. |
| `added_offered`, `added_failed` | counts, packets | Same full-run measures for additional critical flows offered during episodes, including demand denied by the gate. Each hard count equals its base plus added counts. |
| `startup_offered`, `startup_failed` | counts, packets | Critical arrivals in the pooled startup cohorts and the failed subset. For start s, include base arrivals in [s − base deadline, s + 60) and additional arrivals in [s, s + 60). The startup rate divides failures by offered packets after pooling within each run. |
| `blocked_count`, `pre_effective_count` | counts, packets | New critical packets discarded by the gate at generation and new critical packets admitted before the required configuration was effective, respectively. Each rate uses `added_offered` over the full horizon. The latter counts a release event regardless of eventual success. |
| `resource_share` | real, fraction | Time average of the active share over [0, H). The 1 ms share is repeated through finer service substeps. |
| `allocated_bytes`, `served_bytes` | reals, bytes | Sum of active share times realized capacity for each slot, and actual bytes transmitted on the bottleneck. Both cover [0, H) and exclude draining. Actual service includes partial transmissions, even on packets that later expire. Fractional service budgets are preserved. |
| `elastic_offered_bytes`, `elastic_delivered_bytes` | reals, bytes | All elastic bytes offered over [0, H) and bytes of those packets completed by their deadlines, including eligible drain completions. Divide delivered by offered for full-run elastic goodput. |
| `profile_switches` | count, transitions | Effective profile changes, including returns to the base profile during draining. The periodic sensitivity design has one activation and one return. |
| `external_trace_hash` | hexadecimal string, where present | SHA-256 identifier of the generated workload, episode timing and capacity realization. Registration offsets can change event timing at the same seed. A seed alone does not imply matching inputs between designs. |

For packets generated within a run, assess outcomes through the original deadlines. Use equal-run means of the individual fractions unless indicated otherwise. A packet-weighted estimate divides the sum of the failure counts by the sum of offered counts. These estimates can differ when the number of packets varies with the seed. The 1% objective concerns mean startup and full-run deadline failures separately. It does not constrain the generation-blocking fraction.

### Preparation timing and release rules

`timing/runs.csv` reports the 12 s preparation tests. `acknowledgment/runs.csv` reports the 4.2 s observation and timer tests. Their additional fields are:

| Column(s) | Type and unit | Interpretation |
|---|---|---|
| `block`, `condition` | strings | `A_scheduled` varies the command lead. `A_registered` varies the lag from registration to first onset. `fixed60_leadN` and `uniform30to90_leadN` specify a fixed 60 ms or discrete uniform target delay and a lead or lag of N ms. Suffix `random` draws the onset lag uniformly from integers 20–140 ms. `B_release` comprises the main `uniform30to90` series, the independent `sensitivity` series and `synthetic_tail_stress` extending the delay support to 120 and 150 ms. |
| `arm` | string | Same as `method` for these two tables. `ackN` uses N ms observation delay and `timerN` uses a timer of N ms from issuance. `ack_uniform0to30` varies the observation delay over integers 0–30. `ack_loss01`, `ack_loss05` model 1% and 5% per-attempt loss with immediate observation on success. `ack15_loss01` adds 15 ms to the 1% loss case. |
| `physical_trace_hash` | hexadecimal string | SHA-256 identifier of the physical action schedule, including directions, episodes, requests and effect times. Check it together with the external trace when varying the observation or release rule. |
| `contract_offered`, `contract_failed`, `base_full_offered`, `base_full_failed` | counts, packets | Original metric names for `added_offered`, `added_failed`, `base_offered`, `base_failed`, respectively. |
| `contract_accepted`, `failed_after_gate` | counts, packets | Added critical packets passing the gate and the subsequent deadline failures among them. |
| `activated_deadline_failure_rate` | real, fraction | `failed_after_gate / contract_accepted`, blank when all added packets were withheld. This conditional outcome does not replace offered-demand rates. |
| `startup_blocked` | count, packets | Additional packets blocked at generation in the startup windows. |
| `resource_area` | real, fraction × ms | Time integral of the share. Divide by `duration_ms` to obtain `resource_share`. |
| `base_elastic_potential_bytes`, `base_elastic_delivered_bytes` | reals, bytes | Elastic bytes offered outside episodes and the on-time subset, classified by generation time. These fields also appear in the resource study. |
| `base_elastic_goodput_ratio`, `all_elastic_goodput_ratio` | reals, fractions | On-time elastic bytes divided by offered elastic bytes outside episodes or across the full run, respectively. |
| `start_ms`, `request_ms`, `effect_ms`, `ack_ms`, `gate_ms` | integers, ms | First onset, target request, target effect, first delivered ACK and first gate opening for the first episode. ACK time is blank for timers and all-attempt loss. An ACK arriving after timeout may be recorded even though the gate remains closed. A gate that never opens has a blank time. |
| `delay_ms` | integer, ms | Physical target delay for the first episode, equal to effect minus request. |
| `ack_timeout_count` | count | Number of episode gates that timed out at 120 ms from the request. |

- `timing/episodes.csv` spans **both** timing and observation studies. Join by `run_id`. The composite key is (`run_id`, `episode`). The integer `episode` identifies an onset, `start_ms` and `end_ms` bound that episode. `startup_offered` and `startup_failed` are per-episode packet counts. `request_ms`, `effect_ms`, `ack_ms` and `gate_ms` now refer to this episode. One registration and confirmation can serve multiple onsets.
- `timing/registration.csv` gives sensing boundary counts in both studies. The string `phase` selects existing (`base`) or additional (`added`) demand generated before (`pre_first_effect`) or at/after (`post_first_effect`) initial target effect. For each (`run_id`, `phase`), integers `offered`, `failed`, `blocked` count packets. Failure and blocking fractions use `offered` within that phase and are undefined for empty phases.
- `acknowledgment/attempts.csv` covers the 4.2 s ACK arms. Within each `run_id`, `attempt` is the transmission index, `effect_ms` the target effect time, `receive_ms` the scheduled arrival time of that attempt and `lost` a Boolean. When lost, the scheduled time is counterfactual. No messages are required by the timer.
- `calibration/timer.csv` uses independent calibration draws. Each `run_id` represents one (`scenario`, `seed`) with integer configuration delay `delay_ms`. The empirical percentile at probability p is order statistic ceil(p × n), counting from one within each workload.

### Reservation comparison

`resources/runs.csv` compares sensing policies `registered_compiler` (preregistration), `permanent_matched_target` (standing 95% FIFO), `reactive_ack` (request at onset and wait for confirmation) and `two_phase_matched` (staged version with immediate ingress commit at readiness). `control_messages_extra` and `control_bytes_extra` are integer counts for the extra commit exchange relative to the basic request and confirmation. `resource_trace_sha256` is the hexadecimal SHA-256 identifier of the active share at each slot. The outside-episode elastic byte fields are defined above. `resources/episodes.csv` has the same episode identifiers, start/end times and startup counts as the timing episode table.

### Distributed acknowledgment tests

`acknowledgment/scaling.csv` covers the 1,200 state-machine runs. No packet latency or delivered throughput is measured in this test.

| Column(s) | Type and unit | Interpretation |
|---|---|---|
| `node_count`, `required_scope_count` | counts | Required nodes and confirmation scopes, one scope per node. |
| `ack_loss_probability` | real, fraction | Per-attempt probability of report loss. |
| `completion_ms`, `extra_blocking_ms` | integer, ms | Time all required reports first satisfy the gate, blank if the attempt times out. Blocking is capped at 100 ms and equals that cap on timeout. |
| `timed_out`, `pre_effective_release`, `control_link_bandwidth_modelled` | Booleans | Timeout status, whether premature release occurs in the abstract protocol and whether link bandwidth is modeled. The latter two flags are fixed false by the design. |
| `command_messages`, `ack_messages`, `ack_received` | counts | Commands sent, ACKs attempted including losses, and ACKs delivered. |
| `total_control_messages`, `total_control_bytes` | counts, messages and bytes | Commands plus generated reports. Each attempted exchange counts 96 command bytes and 128 report bytes. |
| `trace_hash` | hexadecimal string | SHA-256 identifier of the ordered node/arrival list. |

`acknowledgment/cases.json` is a list of ten deterministic protocol tests. The string `case` is each test's identifier. The list `message_log` is in reception order. Each entry contains integer `at_ms` (receive time), a `message` object, Boolean `accepted` (stored as latest report), nullable string `reason` (reason for rejection, null on acceptance) and Boolean `gate_open` after processing it. Each message has string `node`, `scope` and `config_id`, integer `sequence`, status string `kind` (effective or revoke), and integer times `event_time_ms`, `arrival_time_ms` and `lease_until_ms` for the event, receipt and exclusive lease expiry. The list `observations` records gate probes after all messages at each time `at_ms`, with Booleans `expected_gate_open` and `actual_gate_open`. `unobserved_revocation_risk_window_ms` is the [start, end) pair of integer times for the delayed revocation, null otherwise. Boolean `pass` compares expected and observed gate decisions. It does not assert packet delivery.

### Delivery feedback

`feedback/runs.csv` compares `monitor_fixed` and `monitor_adapt` on the same periodic-control input at each seed. `feedback_trigger_ms` and `feedback_effect_ms` are the integer times of the first upgrade request and its first effective local acknowledgment. They are blank if absent. `feedback_requests` and `renegotiation_needed` count upgrade requests and flags. `recovery_time_ms` is the time from 3,000 ms to the second of two successive eligible readings at or below 1% in the first episode. Only windows fully after the change enter this calculation. A blank marks right censoring at the episode end. `restricted_recovery_ms` uses 1,800 ms in that case. Integer `phase_0_3000_offered`, `phase_3000_5000_offered`, `phase_5000_12000_offered` and corresponding `_failed` columns count all critical packets generated in the indicated half-open intervals and their failures. `feedback/episodes.csv` uses the same identifiers, boundaries and startup counts as the resource episode table.

`feedback/events.csv` is a long table of decisions. Join by `run_id` and sort by integer `event_id` to retain order, including events sharing `time_ms`. Each row refers to a monitor check, upgrade request, effective acknowledgment or flag (`event`, string). Fields inapplicable for that event type are blank.

| Column(s) | Type and unit | Meaning |
|---|---|---|
| `episode`, `current_q` | integers | Episode index during the check and active profile level. Levels 1, 2 and 3 map to 35%, 65% and 95%. |
| `matured`, `failed`, `observed_rate` | counts and fraction | Eligible critical arrivals in the prior 200 ms with deadlines by the check, their failures and the failure ratio. Requests retain the triggering ratio. |
| `expected_effect_ms`, `target_q` | integers | Scheduled effect time and requested level. |
| `from_q`, `to_q`, `queue_bytes` | integers and real bytes | Old and new levels and queue occupancy at the upgrade. Floating-point residue near zero may occur. |
| `reason` | string | Why the controller called for renegotiation. The flag preserves deadlines. |

### Channel and service resolution

`sensitivity/runs.csv` holds the 4.2 s periodic-control test with immediate local confirmation (`ack0`). A finer step partitions each 1 ms budget without changing the underlying arrival, control or channel process.

| Column(s) | Type and unit | Meaning |
|---|---|---|
| `channel`, `delay_mode` | strings | Channel law (`original` or `persistent`) and physical delay model (`fixed60` or `jitter`). |
| `dt_ms`, `delay_ms` | real and integer, ms | Service substep duration and realized target configuration delay. |
| `trace_hash` | hexadecimal string | SHA-256 identifier of the byte-capacity trajectory for each channel realization. |
| `offered`, `failed`, `success` | counts | Total critical arrivals and their failures and successes, with the first two also given by `hard_offered` and `hard_failed`. |
| `blocked`, `rejected`, `queue_loss`, `deadline_expired` | counts | Generation blocking, rejection, bottleneck overflow and expiry for critical traffic. `blocked` equals `blocked_count`. |
| `early_release`, `fallback` | counts | Pre-effect releases and fallback actions. Both are zero under this fixed policy. |
| `bg_offered_bytes`, `bg_delivered_bytes` | bytes | Original background field names for the two full-run elastic byte counts. |
| `allocated_bytes_horizon`, `used_bytes_horizon`, `reserved_fraction_ms` | reals, bytes or fraction × ms | The allocated and served bytes before draining and integral of the active share in the same period. |
| `low_ms`, `low_visits`, `longest_low_ms` | integers | Time in low state, number of low-state spells and longest spell in ms during [600, 3400). |
| `low_generated`, `low_generated_failed` | counts | Critical packets generated during such low-state slots and the failed subset. Use their ratio only when the first count is positive. |
| `low_queue_growth_B`, `peak_queue_bytes` | reals, bytes | Sum of net queue size changes across those low-state slots and maximum end-of-slot backlog over the run. |
| `mean_success_latency_ms` | real, ms | Mean generation-to-completion time among successfully delivered critical packets, using substep completion times. |

## Configuration files

The JSON objects in [configs](../configs/) hold the common model and
condition-specific settings. Parameters have no missing values. A field
specific to one mode, such as an event period, is absent in other modes.
Durations, absolute times and packet sizes are integers. Times use ms
and sizes use bytes unless indicated otherwise. Fractions and probabilities
are unitless numbers in [0,1]. A window is a two-integer array [start,end)
with an exclusive end. A seed range or random integer range includes
**both** endpoints. Arrays of named conditions enumerate separate tests.

### Common keys

| Field | Type | Meaning |
| --- | --- | --- |
| `scenario`, `scenarios` | string, array of strings or object keyed by workload | The evaluated workload or workload list. In `nominal.json`, the object defines each traffic model. Keys are `periodic_control`, `xr_frame` and `event_sensing`. |
| `duration_ms` | integer | Arrival horizon H, before queue drain. |
| `seed_range`, `screen_seed_range`, `validation_seed_range`, `scheduled_seed_range`, `registered_seed_range`, `calibration_seed_range`, `core_seed_range`, `sensitivity_seed_range` | integer pair | First and last seed for the named population, with last − first + 1 trials per combination. See [SEEDS.md](SEEDS.md). |
| `methods`, `actions` | array of strings | Included comparison policies, joined to the method label in each study. |
| `episode_start_ms`, `scheduled_episode_start_ms`, `registered_first_event_ms` | integer | Fixed onset for the specified study. |
| `scheduled_episode_ms`, `scheduled_episode_duration_ms` | integer | Length of a scheduled episode. |
| `command_lead_ms`, `command_leads_ms` | integer or integer array | Time between issuing a scheduled target command and the intended start. |
| `ack_observation_delay_ms` | integer | Time between physical effect and observed confirmation, before any loss or retry. |
| `registered_request_ms`, `registration_request_ms` | integer | Time the single registration command is issued. |

### nominal.json

| Field | Type | Meaning |
| --- | --- | --- |
| `time_step_ms`, `startup_window_ms` | integer | Base simulation slot and the startup interval following onset. The existing-flow cohort also includes one prior base deadline. |
| `risk_target` | fraction | Mean deadline-failure target, applied independently to startup and full-run performance. |
| `queue_bytes`, `source_queue_bytes` | integer | Shared bottleneck and deferred elastic source limits, respectively. |
| `actuation_delay_ms`, `minimum_dwell_ms`, `notice_lead_ms` | integer | Nominal command-to-effect time, minimum target duration for the nominal reactive controls and advance notice for scheduled service. |
| `schedulers`, `ingress_ratios`, `base_ingress_ratio`, `profile_shares` | string array, fraction array, fraction, fraction array | Candidate disciplines, candidate target ingress factors, base ingress factor and capacity fractions in ascending profile index order. |
| `degradation_cost_weight`, `switch_cost` | numbers | Penalties per unit reduction in elastic ingress and per effective switch. |
| `base_capacity_bytes_per_ms`, `channel_transition` | number array and probability matrix | Nominal capacities in bytes/ms and one-step transition probabilities in high, medium, low order. Rows index the prior state, columns the new state. |
| `channel_noise_sigma`, `minimum_capacity_bytes_per_ms` | numbers | Standard deviation of the Gaussian log multiplier and capacity floor after perturbation. |
| `capacity_extra_ms`, `drain_extra_ms` | integer | Additional time beyond H plus the maximum packet deadline for trace generation and draining, respectively. |

Each object in `scenarios` has the following traffic fields.

| Field | Type | Meaning |
| --- | --- | --- |
| `notice_model` | string | Scheduled start or registered envelope. |
| `critical_period_ms`, `critical_deadline_ms`, `critical_bytes` | integer | Base critical stream period, relative deadline and packet size. Scheduled added streams use the same values. |
| `base_sessions`, `episode_extra_sessions` | integer | Number of ongoing critical streams and additional scheduled streams during an episode. |
| `event_period_ms`, `event_deadline_ms`, `event_bytes`, `event_streams`, `event_duration_ms` | integer | Added sensing stream period, relative deadline, packet size, stream count and event length. |
| `elastic_period_ms`, `elastic_deadline_ms`, `elastic_bytes` | integer | Background stream period, relative deadline and packet size. |
| `elastic_streams_base`, `elastic_streams_episode` | integer | Total elastic streams outside and inside episodes. |
| `elastic_floor`, `elastic_action` | fraction and string | Required mean in-episode on-time elastic byte fraction and the ingress restriction rule (drop or defer). |
| `start_slack_ms`, `allow_best_effort` | integer and boolean | Per-workload start flexibility and underlying contract permission. A failing joint admission check rejects the additional contract before any best-effort mode is considered. |

The `admission`, `fig3a` and `registration` objects also use the following fields.

| Field | Type | Meaning |
| --- | --- | --- |
| `base_elastic_floor`, `risk_guard_fraction`, `quality_guard` | fractions | Outside-episode minimum, multiplier on the critical target and additive margin on each elastic minimum for screening. |
| `safe_base_candidate_id`, `accepted_pairs` | string and map of strings | Fixed fallback check and accepted pair per scenario. Profile IDs give the resource index, scheduler and ingress ratio. Pair IDs join base and target with `__to__`. |
| `source_balance_tolerance_bytes`, `network_balance_tolerance_bytes` | numbers | Maximum absolute byte-conservation error at the source and bottleneck. |
| `matched_reactive_control` | string | Extra reactive policy with ACK gating on the nominal traces. |
| `periodic_control_episodes_ms`, `xr_frame_episodes_ms`, `event_first_window_ms` | window arrays or window | Fixed episode boundaries for the long scheduled workloads and the first sensing event. |
| `event_later_anchors_ms`, `event_offset_range_ms` | integer arrays | Two subsequent sensing onset anchors and the support endpoints for the independent additive offsets. |
| `request_ms`, `effective_ack_ms`, `control_transition_horizon_ms` | integer | Registration request, nominal confirmation and the registration risk interval length after confirmation for existing packets. |

### variable_delay.json, timing.json and resource_comparison.json

| Field | Type | Meaning |
| --- | --- | --- |
| `actual_action_delay_support_ms`, `conservative_timer_ms`, `deactivation_delay_ms` | integer array and integers | Ordered target-delay support shared with the standard timing and ACK tests, timer length from the request and deterministic return-command delay. |
| `actual_delay_conditions` | string array | Fixed 60 ms or uniform selection from the five standard delays. |
| `first_event_leads_ms`, `random_event_lead_ms` | integer arrays | Fixed request-to-first-event gaps and the inclusive endpoints of the random-gap alternative. |
| `event_reactive_action_delay_ms`, `prepare_delay_ms` | integer | Delay of an onset-triggered resource request and the installation time of the two-phase target. |
| `ready_delay_ms`, `commit_delay_ms`, `commit_timeout_ms` | integer | Additional time to observe readiness, subsequent delay to commit and deadline for commit acknowledgment measured from the prepare request. |
| `extra_commit_messages`, `extra_commit_bytes` | integer | Additional total messages and bytes per matched two-phase run. |

### acknowledgment.json

| Object | Field | Type and meaning |
| --- | --- | --- |
| `packet` | `core_arms`, `sensitivity_arms`, `tail_arms` | String arrays specifying the release policies for each experiment. ACK suffixes denote observation delay in ms, uniform jitter or loss. Timer suffixes denote duration in ms. |
| `packet` | `ack_loss_probability` | Per-attempt loss by policy. `ack_loss01` and `ack_loss05` use zero delay. `ack15_loss01` uses 15 ms. Unlisted arms have no loss. |
| `packet` | `ack_retry_interval_ms`, `ack_max_retries`, `control_timeout_ms` | Integers giving spacing, retries beyond the initial ACK and timeout from target request. |
| `packet` | `timer_quantiles`, `ack_jitter_range_ms`, `tail_delay_support_ms` | Probability array for timer calibration, integer pair for jitter and ordered integer array for the extended delay support. |
| `state` | `required_scopes`, `target_config_id` | String array for deterministic report sources and the required version string. |
| `state` | `ack_lease_ms`, `report_arrivals_ms`, `revoke_event_ms`, `delayed_revoke_arrival_ms` | Integer expiry measured from time zero, arrival array in scope order, physical revocation time and receipt time in the delayed case. |
| `state` | `command_bytes`, `ack_bytes`, `revoke_bytes` | Integer sizes per modeled message. The scaling test charges commands and reports only. |
| `state` | `retransmit_interval_ms`, `retransmit_max`, `timeout_ms` | Integer attempt interval, retries after the first attempt and maximum wait in the node-count study. |
| `state` | `node_counts`, `message_observation_delay_support_ms`, `message_loss_probabilities` | Integer counts, integer array of observation delays and per-attempt loss probabilities. |

### feedback.json, channel_sensitivity.json and statistics.json

| Field | Type | Meaning |
| --- | --- | --- |
| `environment_change_ms`, `capacity_multiplier_after_change` | integer and fraction | First affected slot and multiplicative scale on the perturbed, floored capacity from then on. |
| `monitor_interval_ms`, `monitor_window_ms`, `minimum_matured_critical_jobs` | integer | Check spacing, lookback width and minimum number of packets with deadlines reached by the check. |
| `failure_trigger_rate`, `cooldown_ms`, `action_to_effect_ms` | fraction and integers | Strict intervention threshold, minimum time from a request decision to reconsideration and upgrade delay. |
| `candidate_upgrade`, `max_upgrades_per_episode`, `stage_boundaries_ms` | string, integer and integer array | Target profile, action limit and successive generation-time cut points for phase counts. |
| `episode_ms`, `issue_ms` | window and integer | Activity window and command instant for the short periodic test. |
| `delay`, `channel`, `steps_per_ms`, `persistent_low_transition` | string arrays, integer array and probability array | Configuration delay modes, channel variants, equal service subdivisions per millisecond and replacement transition row from the low state. |
| `confidence`, `alpha`, `validation_t` | numbers | Confidence level, tail probability and one-sided Student critical value for profile validation. |
| `fig3`, `timing`, `timing_contrasts`, `reservation`, `state`, `feedback`, `sensitivity` | objects | Each holds integer `seed` and `replicates` for the corresponding bootstrap. The distinction between individual timing arms and matched contrasts is specified in [SEEDS.md](SEEDS.md). |

## Tables generated by the analysis scripts

CSV files use a header row, decimal points and no thousands separators. A difference in **pp** is a percentage-point difference. Values appear at computation precision. Round only after averaging.

### Figure 3

In `results/fig3_summary.csv`, `panel`, `scenario` and `method` identify the input group. Integer `n` is the number of runs. Real `mean_pct`, `low_pct` and `high_pct` are the equal-run estimate and the two endpoints of its pointwise 95% percentile interval, all in percent. The metric is startup deadline violations in (a) and activation blocking in (b). In `fig3_paired.csv`, `minuend` and `subtrahend` give the two policy names in subtraction order. `n_pairs` counts matched seeds. The corresponding fields `reduction_pp`, `low_pp` and `high_pp` use percentage points. The inset reuses the three contract-driven cells of (a).

### Common group keys

In `resource_summary.csv` and `statistical_summary.csv` the first six text fields identify a group or a contrast. The two reference fields are both empty for a single group. A contrast always subtracts the reference value from the named group **within each seed**. The sign must be interpreted using the outcome. A positive failure reduction in the feedback comparison uses fixed minus adaptive. The corresponding share difference is negative. Reverse its sign to report the extra share used by adaptation.

| Field | Interpretation |
|---|---|
| `study` | Input subdirectory, except `state` identifies the scaling and deterministic confirmation tests. |
| `scenario` | Traffic workload, or `multi_node` for state tests. |
| `condition` | Figure panel, lead or ACK condition, channel/delay/step in ms, or node count and loss probability. `nominal` identifies the default design of that study, including the capacity reduction in the feedback test. |
| `method` | Policy name, `timer` for calibration or `confirm` for state tests. |
| `reference_condition`, `reference_method` | Second group in the same study and workload. |
| `n` | Integer number of runs or pairs, eligible conditional runs, individual episodes, calibration draws or state cases as indicated by the metric. |

### Resource estimates

`duration_ms` is the integer arrival horizon. Each remaining field is a real mean, or the mean difference between matching measurements. Share, utilization and delivery contrasts use percentage points. Divide byte values by 1,000,000 for decimal MB.

| Field | Definition |
|---|---|
| `share_pct` | 100 times the time average of active resource fractions. |
| `allocated_bytes`, `served_bytes` | Actual capacity integral and actual service integral on [0,H), in bytes. The scripts aggregate the horizon counters in the public tables. |
| `unused_bytes` | Allocated minus served bytes, same horizon. |
| `utilization_pct` | Mean of 100 times the ratio of served bytes to allocated bytes within each run. Both counters exclude queue draining. Paired differences are expressed in percentage points. |
| `on_time_bytes` | Successful base and additional packet counts times their respective sizes plus on-time elastic bytes. Classify by generation before H and follow through drain. This differs from pre-drain byte service. |
| `elastic_bytes`, `elastic_delivery_pct` | Timely elastic bytes and 100 times their ratio to generated elastic bytes. |

### Statistical estimates

`metric` is defined below. `unit` is percent, pp, count, ms or bytes. `estimate` is the equal-weight mean, paired mean difference or empirical percentile specified by the metric. `low95` and `high95` are real two-sided percentile endpoints. Blank fields indicate that the analysis does not compute this interval for the row. `upper95` is the separate one-sided bounded-mean limit for nominal contract-driven startup and full-run risk. The procedure is documented in [SEEDS.md](SEEDS.md).

Where a ratio is reported, `numerator` and `denominator` are the integer totals in the indicated sample, with `pooled_pct` their ratio times 100. These are blank for contrasts, non-ratio metrics and summaries without pooled counts. `under_target` counts runs or individual windows with risk strictly below 1%, where applicable. `positive`, `tied`, `negative` count the signs of individual paired differences and are blank outside contrasts.

| Metric | Population and operation |
|---|---|
| `startup`, `full`, `existing`, `additional` | Critical failures over offers in the combined startup windows or over the full horizon for all, base or new packets, respectively. |
| `blocking`, `premature` | Generation-time discards or pre-effective releases over all new offers. |
| `elastic_delivery`, `on_time_startup` | Elastic delivery ratio by bytes, or the negative of the paired startup failure difference. |
| `conditional_after_gate` | Average failure percentage among accepted new traffic, excluding runs with no such packets. |
| `switches`, `feedback_requests`, `renegotiation_needed`, `queue_loss`, `deadline_expired` | Mean counts per run of the corresponding logged events. |
| `upgrade_before_change` | Percentage of runs with the first upgrade request before the capacity change. Runs without a request stay in the denominator. |
| `success_latency`, `low_occupancy` | Mean of successful critical-packet mean latencies in ms, and percentage of active episode time in the low state. |
| `blocks_at_Nms` | Mean blocked packets among runs with realized delay N ms. |
| `episode_failure` | Mean of episode-specific startup fractions. The sample size and target count refer to episodes rather than pooled runs. The short sensitivity test has one episode per run. |
| `episodes_with_miss_given_low_spell` | Fraction of qualifying periodic windows with any miss, conditioning on at least six consecutive low slots within the first 60 ms. |
| `first_before_ready`, `first_at_or_after_ready` | Mean first-window failure percentage under random sensing gaps, split by first onset relative to effect. |
| `p95`, `p99` | Order statistic of the independent calibration delays, rank ceil(q n), in ms. |
| `timeouts` | ACK timeouts per packet experiment run, or percent of scaling runs ending in timeout. |
| `extra_blocking_ms`, `total_control_bytes`, `total_control_messages` | Mean values from the node-scaling table, including timeouts and retries. |
| `matched_cases`, `revocation_lag` | Percentage of deterministic cases with every gate observation correct, and end minus start of the delayed revocation interval in ms. |

### Admission estimates

`admission_summary.csv` groups the admission table by `scenario`, `stage`, `base_profile` and `target_profile`. `n` is the integer number of runs. Each critical stem in the admission input table and the elastic stems `elastic_outside`, `elastic_inside` produce real `_pct` equal-run means. Each `_bound_pct` is the validation upper limit for violations or lower limit for elastic delivery, in percent. Screening uses point estimates, leaving bounds blank. Non-applicable fallback endpoints remain empty. `cost` is the dimensionless screening objective. Fallback rows have no target or selection. Validation and fallback have no screening cost.

| Field | Definition |
|---|---|
| `max_source_abs_error_bytes` | Maximum absolute source byte-balance residual across runs in the group, in bytes. |
| `max_network_abs_error_bytes` | Maximum absolute bottleneck byte-balance residual across runs in the group, in bytes. |
| `accounting_ok` | Equals 1 if every run satisfies both byte-conservation tolerances and 0 otherwise. |
| `passed` | Equals 1 if the group meets the performance criteria for its stage and `accounting_ok` is 1. Otherwise it equals 0. |
| `selected` | Equals 1 for the screening winner and its independent validation row, irrespective of the validation outcome. Other candidates receive 0. The fallback entry is blank. |
