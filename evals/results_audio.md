# Eval results (50 orders, from noisy voice notes through Whisper)

| Engine | Exact order | Line precision | Line recall | Unknown item flagged | p50 | p95 | Cost |
|---|---|---|---|---|---|---|---|
| rules | **78%** | 90% | 88% | 0% | 1.0 ms | 1 ms | $0.000 |
| claude | **100%** | 100% | 100% | 100% | 1640.5 ms | 4154 ms | $0.189 |

## Exact match by case type

| Type | rules | claude |
|---|---|---|
| asr | 3/4 | 4/4 |
| chitchat | 3/3 | 3/3 |
| edit | 6/10 | 10/10 |
| ellipsis | 0/1 | 1/1 |
| idiom | 3/4 | 4/4 |
| no_qty | 1/1 | 1/1 |
| not_found | 3/4 | 4/4 |
| pending | 5/7 | 7/7 |
| self_correction | 0/1 | 1/1 |
| simple | 16/16 | 16/16 |
| slang | 3/3 | 3/3 |
| telegraphic | 0/1 | 1/1 |
| usual | 4/6 | 6/6 |
| word_order | 0/1 | 1/1 |

## rules: 11 wrong

- #6 said "lo de siempre y una caja más de tónica", Whisper heard "Lo de siempre y una caja más de Tonica." expected `{'cruz30': 1, 'tonica': 3, 'hielo': 15}` got `{'cruz30': 1, 'tonica': 1, 'hielo': 15}`
- #7 said "Quiero un par de cajas de coca zero", Whisper heard "Quiero un par de cajas de coca-siru." expected `{'coca0': 2}` got `{'coca33': 2}`
- #15 said "ponme alhambras, cuatro cajas", Whisper heard "Ponme aljambras 4 cajas." expected `{'alham': 4}` got `{}`
- #21 said "4 barriles cruzcampo 2 cajas tonica 40 hielo", Whisper heard "4 barriles Cruzcampo 2 caja hastaánica 40 hielo." expected `{'cruz30': 4, 'tonica': 2, 'hielo': 40}` got `{'cruz30': 4, 'hielo': 40}`
- #27 said "otro barril más", Whisper heard "Otro barril más." expected `{'cruz30': 3, 'hielo': 20}` got `{'cruz30': 2, 'hielo': 20}`
- #29 said "dos kilos de café, no, mejor tres", Whisper heard "2 kilos de café, no, mejor 3." expected `{'cafe': 3}` got `{'cafe': 2}`
- #31 said "Buenos días, para mañana quince bolsas de hielo, dos cajas de coca cola cero y una de fanta naranja", Whisper heard "Buenos días, para mañana quince bolsas de hielo, dos cajas de Coca-Cola Zero y una de Fanta Naranja." expected `{'hielo': 15, 'coca0': 2, 'fanta': 1}` got `{'hielo': 15, 'coca33': 2, 'fanta': 1}`
- #32 said "mándame tres coca colas zero y dos normales", Whisper heard "Mándame 3 Coca-Cola Siro huidos normales." expected `{'coca0': 3, 'coca33': 2}` got `{'coca33': 3}`
- #36 said "una caja de champán y dos de rioja", Whisper heard "Una caja de champánidos de Rioja." expected `{'tinto': 2}` got `{'tinto': 1}`
- #37 said "perfecto pero que el hielo sean veinte", Whisper heard "Perfecto pero que el hielo sean 20." expected `{'servi': 4, 'coca33': 2, 'hielo': 20}` got `{'servi': 4, 'coca33': 2, 'hielo': 1}`
- #45 said "lo de siempre pero dos barriles en vez de uno", Whisper heard "Lo de siempre pero dos barriles en vez de uno." expected `{'cruz30': 2, 'tonica': 2, 'hielo': 15}` got `{'cruz30': 1, 'tonica': 2, 'hielo': 15}`

## claude: 0 wrong

