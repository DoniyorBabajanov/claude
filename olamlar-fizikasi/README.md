# «Olamlar fizikasi» — kitob uchun rasmlar

Topshiriqdagi 19 ta rasm, kitobdagi raqamlanish bo‘yicha.

| Papka / fayl | Nima bor |
|---|---|
| `svg/rasm_X-Y.svg` | Vektor asl nusxa. Ikki qatlam: **rasm** va **yozuvlar** (yozuvlar tahrirlanadigan matn). |
| `png/rasm_X-Y.png` | 300 dpi rastr nusxa (to‘liq kenglik — 1323 px). |
| `olamlar_fizikasi_rasmlar_maket.pdf` | Har bir rasm A5 sahifada haqiqiy o‘lchamda, kitobdagi izohi bilan. |
| `olamlar_fizikasi_rasmlar_oq-qora.pdf` | O‘sha maket oq-qora ko‘rinishda — bosmani tekshirish uchun. |
| `generator/` | Rasmlarni chizgan dastur (Python + Chromium). |

## O‘lchamlar

| Rasm | O‘lcham (eni × bo‘yi) |
|---|---|
| 2.1, 4.1 | 112 × 50 mm |
| 2.2, 3.1, 4.4, 5.1, 5.3 | 112 × 70 mm |
| 3.2, 4.2, 6.3 | 112 × 60 mm |
| 6.2 | 112 × 55 mm |
| 6.1 | 112 × 112 mm (to‘liq kenglik, kvadrat) |
| 2.3, 3.3, 3.4, 4.3, 6.4 | 54 × 54 mm (yarim kenglik, kvadrat) |
| 2.4 | 54 × 76 mm (yarim kenglik, ikki qism ustma-ust) |
| 5.2 | 54 × 64 mm |

## Uslub

- Palitra: to‘q ko‘k `#1F3A5F`, oltinrang `#A67C2E`, och qaymoq `#F3EEE3`, kulrang tuslar.
  Yagona urg‘u rangi — terrakota `#B8553A` (barcha rasmlarda bir xil).
- Asosiy chiziq — 0,75 pt. Faqat to‘r va tekstura chiziqlari (setka, to‘lqin
  frontlari, Kalabi–Yau to‘ri) ingichkaroq, 0,4–0,5 pt.
- Shrift: Arial / Helvetica (8–9 pt). Yozuvlarda o‘, g‘ — kitob matnidagi kabi `‘` belgisi bilan.
- Hamma rasm oq-qora bosmada tekshirildi (`..._oq-qora.pdf`). 6.2 dagi rang shkalasi
  yorqinlik bo‘yicha bir tomonga o‘sadi: oq-qorada ham «sovuq — to‘q, issiq — och» bo‘lib qoladi.

## Topshiriqdan farqlar va izohlar

- **2.1** — muallif qarori bilan fotorealistik; asosiy variant `chatgpt/` papkasida (pastga qarang). Vektor variantida 6 siluet orasida xira oraliq siluetlar bor.
- **2.3** — EHT suratidan nusxa ko‘chirilmagan, o‘z chizmamiz. Asl EHT suratini ishlatsangiz:
  CC BY 4.0, manba — «EHT Collaboration».
- **3.4** — «bir atom qalinlikda» yozuvini aniq ko‘rsatish uchun pastga varaqning yon tomondan
  ko‘rinishi (bir qator atom) qo‘shildi.
- **4.1** — uchlar soni «1 ta uch», «2 ta uch», … ko‘rinishida yozilgan. Tesseraktda 16 ta uch va
  32 ta qirra borligi dasturda tekshiriladi.
- **4.3** — kvintik Kalabi–Yau kesimi tenglamalardan (n = 5, 25 ta bo‘lak) hisoblab chizilgan;
  boshqa rasmdan ko‘chirilmagan.
- **5.1** — ixtiyoriy pastki lenta (10, 100, 10 000 elektron) qo‘shilgan. Ekrandagi yo‘llar
  va punktir «yorug‘ yo‘nalishlar» aniq yo‘l farqi bo‘yicha hisoblangan.
- **5.3** — «vaqt →» matn sifatida berilgan (tahrirlash oson bo‘lsin).
- **6.2** — tasodifiy izotrop maydon, Mollveyde proyeksiyasi; ESA Planck xaritasidan nusxa emas.
- Topshiriqda avval qora qalamda eskiz so‘ralgan edi. Bu yerda darhol rangli variantlar tayyorlandi;
  ilmiy aniqlikni tekshirib, izohlarni bering — tuzatish oson.

## Blender varianti (barcha 19 rasm)

Hamma 19 rasm Blender’da (Cycles) ham yaratildi. Yozuvlar Blender’da emas, SVG’ning alohida
«yozuvlar» qatlamida — tahrirlanadigan matn bo‘lib qoladi.

| Papka / fayl | Nima bor |
|---|---|
| `blender/svg/` | Render rasm «rasm» qatlamida, yozuvlar alohida «yozuvlar» qatlamida. |
| `blender/png/` | Yozuvlari bilan, 300 dpi. |
| `blender/render/` | Yozuvsiz toza render, 300 dpi (4.2 uchun lupa ichidagi alohida render ham bor). |
| `blender/blend/` | Blender sahnalari (teksturalar ichiga joylangan) — kamera, yorug‘lik, ranglarni o‘zgartirish mumkin. |
| `olamlar_fizikasi_rasmlar_maket_blender.pdf` | 19 rasmning Blender variantidagi A5 maketi. |
| `olamlar_fizikasi_rasmlar_oq-qora_blender.pdf` | O‘sha maketning oq-qora ko‘rinishi. |

E’tiborga oling:
- Blender rasmlari rastr (300 dpi) va yumshoq soyali hajmli uslubda — topshiriqdagi «tekis vektor
  uslubi»dan farq qiladi. Vektor variant (`svg/`, `png/`) ham saqlangan; qaysi birini olish muallif ixtiyorida.
- **3.1** — topshiriq talabiga ko‘ra figuralar soyasiz va tekis rangda; pastki qism shu sahnaning
  ikkinchi kamerasi — aynan tekislik sathidan olingan render (figuralar chiziq bo‘lib ko‘rinadi).
- **2.3, 3.3** — porlash Blender renderidan keyin qo‘shilgan (faqat yorqin joylarga).
- **6.2** — xarita bo‘rtma relyef sifatida render qilingan; rang shkalasi va ellips chegarasi vektor.
- Ba’zi tushuntiruvchi elementlar (strelkalar, punktir proyeksiya chiziqlari, lupa doirasi, rang shkalasi)
  vektor qatlamda qoldi — ular aniq va ingichka bo‘lishi kerak.
- Unsplash ishlatilmadi: topshiriqning 6-bandi internetdagi rasmlarni, 3-bandi esa fotorealizmni taqiqlaydi.

Qayta yaratish: `pip install bpy` (Blender 5.3, Python 3.13), so‘ng
`cd blender && python3 bl_rasmlar.py 2-2 2-4 3-2 3-4 4-1 4-3 4-4 6-3 6-4 && python3 bl_rasmlar2.py 2-1 2-3 3-1 3-3 4-2 5-1 5-2 5-3 6-1 6-2`.

## Rasm 2.1 — fotorealistik (ChatGPT varianti)

Muallif qarori: «to‘rt o‘lchamli odam» rasmi (2.1) **fotorealistik** bo‘ladi — topshiriqdagi umumiy
«tekis vektor uslubi» talabi bu rasmga tegishli emas. Asosiy variant — muallif ChatGPT’da (GPT Image)
yaratgan rasm, kitob formatiga moslangan:

| Fayl | Nima bor |
|---|---|
| `chatgpt/svg/rasm_2-1.svg` | Rasm + alohida «yozuvlar» qatlami («vaqt (t)» — tahrirlanadigan matn). |
| `chatgpt/png/rasm_2-1.png` | 300 dpi, 112 × 50 mm. |
| `chatgpt/render/rasm_2-1.png` | Yozuvsiz, ~400 dpi. |

Rastrdagi yozuv va strelka olib tashlanib, vektor strelka va tahrirlanadigan matn bilan almashtirildi;
fon toza oq qilindi. Hamma maket PDF’larida 2.1 o‘rnida shu rasm turadi. Vektor (`svg/rasm_2-1.svg`)
va Blender (`blender/svg/rasm_2-1.svg`) variantlari zaxira sifatida qoldi.

## Qayta yaratish

```bash
cd generator
pip install numpy scipy matplotlib pillow
for c in 2 3 4 5 6; do python3 rasm$c.py; done   # svg/
node render.js                                  # png/ (Playwright + Chromium)
node maket.js && node maket.js --oq-qora        # PDF maketlar
```
