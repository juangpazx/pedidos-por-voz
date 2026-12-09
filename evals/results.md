# Eval results (50 orders)

| Engine | Exact order | Line precision | Line recall | Unknown item flagged | p50 | p95 | Cost |
|---|---|---|---|---|---|---|---|
| rules | **82%** | 92% | 90% | 0% | 1.0 ms | 2 ms | $0.000 |
| claude | **100%** | 100% | 100% | 100% | 1697.5 ms | 4641 ms | $0.144 |

## Exact match by case type

| Type | rules | claude |
|---|---|---|
| asr | 2/4 | 4/4 |
| chitchat | 3/3 | 3/3 |
| edit | 6/10 | 10/10 |
| ellipsis | 0/1 | 1/1 |
| idiom | 4/4 | 4/4 |
| no_qty | 1/1 | 1/1 |
| not_found | 4/4 | 4/4 |
| pending | 5/7 | 7/7 |
| self_correction | 0/1 | 1/1 |
| simple | 16/16 | 16/16 |
| slang | 3/3 | 3/3 |
| telegraphic | 1/1 | 1/1 |
| usual | 4/6 | 6/6 |
| word_order | 0/1 | 1/1 |

## rules: 9 wrong

- #6 "lo de siempre y una caja más de tónica" expected `{'cruz30': 1, 'tonica': 3, 'hielo': 15}` got `{'cruz30': 1, 'tonica': 1, 'hielo': 15}`
- #15 "ponme alhambras, cuatro cajas" expected `{'alham': 4}` got `{'alham': 1}`
- #27 "otro barril más" expected `{'cruz30': 3, 'hielo': 20}` got `{'cruz30': 2, 'hielo': 20}`
- #29 "dos kilos de café, no, mejor tres" expected `{'cafe': 3}` got `{'cafe': 2}`
- #31 "Buenos días, para mañana quince bolsas de hielo, dos cajas de coca cola cero y una de fanta naranja" expected `{'hielo': 15, 'coca0': 2, 'fanta': 1}` got `{'hielo': 15, 'coca33': 2, 'fanta': 1}`
- #32 "mándame tres coca colas zero y dos normales" expected `{'coca0': 3, 'coca33': 2}` got `{'coca33': 3}`
- #37 "perfecto pero que el hielo sean veinte" expected `{'servi': 4, 'coca33': 2, 'hielo': 20}` got `{'servi': 4, 'coca33': 2, 'hielo': 1}`
- #45 "lo de siempre pero dos barriles en vez de uno" expected `{'cruz30': 2, 'tonica': 2, 'hielo': 15}` got `{'cruz30': 1, 'tonica': 2, 'hielo': 15}`
- #49 "dos cajas de victoria y dos de alambra" expected `{'vict33': 2, 'alham': 2}` got `{'vict33': 2}`

## claude: 0 wrong

