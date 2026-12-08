# SILVER: development signal only

Gold is Claude's agreed label (silver:claude), not a human's. It is a progress meter and says nothing about agreement with people. DEV file sha256 `b48336d736cf9b96`, 40 chats, 1000 bootstrap draws over chats (95% intervals in brackets), seed 7. With about 40 chats every interval is wide: only large gaps mean anything.

The `claude` column is the labeller's own family answering once: read it as a ceiling-ish line, not as a rival.

| Metric | claude-haiku | rules |
|---|---|---|
| T exact | 0.79 (0.56-1.00) | 0.00 (0.00-0.00) |
| T within 1 | 0.93 (0.78-1.00) | 0.00 (0.00-0.00) |
| I exact | 1.00 (1.00-1.00) | 0.09 (0.00-0.30) |
| I within 1 | 1.00 (1.00-1.00) | 0.18 (0.00-0.46) |
| E exact | 0.67 (0.00-1.00) | 0.00 (0.00-0.00) |
| E within 1 | 1.00 (1.00-1.00) | 0.33 (0.00-1.00) |
| Toxic precision | 0.81 (0.60-0.96) | 0.67 (0.00-1.00) |
| Toxic recall | 1.00 (1.00-1.00) | 0.19 (0.00-0.33) |
| High Risk precision | n/a | n/a |
| High Risk recall | n/a | n/a |
| False alarms /100 calm msgs | 1.0 (0.0-3.4) | 1.0 (0.0-3.4) |
| Invalid JSON rate | 0.00 (0.00-0.00) | 0.00 (0.00-0.00) |
| Mean seconds per chat | 6.69 | 0.41 |
| Chats scored | 40 | 40 |

## By stratum (point values; every stratum is under 30 chats)

| Reader | Stratum | chats | T_exact | I_exact | E_exact | tox_recall | hr_recall | false_alarms_per_100_calm |
|---|---|---|---|---|---|---|---|---|
| claude-haiku | calm | 20 | n/a | n/a | n/a | n/a | n/a | 1.0 |
| claude-haiku | T/I/E chats | 19 | 0.79 | 1.00 | 0.67 | 1.00 | n/a | n/a |
| claude-haiku | toxic chats | 11 | 0.83 | 1.00 | 0.67 | 1.00 | n/a | n/a |
| claude-haiku | group chats (3+ speakers) | 11 | 0.67 | 1.00 | 0.00 | 1.00 | n/a | 0.0 |
| rules | calm | 20 | n/a | n/a | n/a | n/a | n/a | 1.0 |
| rules | T/I/E chats | 19 | 0.00 | 0.09 | 0.00 | 0.19 | n/a | n/a |
| rules | toxic chats | 11 | 0.00 | 0.09 | 0.00 | 0.19 | n/a | n/a |
| rules | group chats (3+ speakers) | 11 | 0.00 | 0.00 | 0.00 | 0.36 | n/a | 0.0 |
