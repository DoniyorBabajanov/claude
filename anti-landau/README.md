# Anti-Landau

L. D. Landau va E. M. Lifshitsning «Nazariy fizika» kursiga o'zbek tilida, ipidan ignasigacha sharh.
Landau qisqa yozgan har bir joy — «oson ko'rish mumkin», «ravshanki» — bu yerda qadamma-qadam ochib berilgan.

## I tom. Mexanika (tayyor)

- `tom1-mexanika/` — LaTeX manba (Overleaf uchun)
- `tom1-mexanika-overleaf.zip` — Overleaf'ga to'g'ridan-to'g'ri yuklash uchun arxiv
- `Anti-Landau-1-tom-Mexanika.pdf` — kompilyatsiya qilingan kitob (≈205 bet)

Asl manba: Л. Д. Ландау, Е. М. Лифшиц. Теоретическая физика. Т. I. Механика. 4-е изд., М.: Наука, 1988
(barcha tomlar: https://alexandr4784.narod.ru/lktf.html).

### Overleaf'da ochish

1. Overleaf → **New Project** → **Upload Project**.
2. `tom1-mexanika-overleaf.zip` faylini tanlang.
3. Kompilyator: **pdfLaTeX** (standart), asosiy fayl: `main.tex`. Hech qanday qo'shimcha sozlash kerak emas.

### Tuzilishi

```
tom1-mexanika/
├── main.tex              asosiy fayl
├── preamble.tex          paketlar, rangli qutilar, makroslar
├── boblar/
│   ├── titul.tex         titul varag'i
│   ├── muqaddima.tex     muqaddima: kitobdan qanday foydalanish
│   └── bob1.tex … bob7.tex   bob kirish so'zlari (paragraflarni ulaydi)
├── paragraflar/
│   └── p01.tex … p52.tex     har bir paragraf alohida fayl (Landaudagi §1–§52)
└── ilovalar/
    ├── ilovalar.tex      A–D ilovalar: variatsion hisob, vektor/tenzor algebra,
    │                     chiziqli differensial tenglamalar, maxsus funksiyalar
    └── lugat.tex         o'zbekcha–ruscha–inglizcha atamalar lug'ati
```

Paragraf raqamlari Landau kitobidagi bilan aynan bir xil: §14 ni tushunmasangiz — `paragraflar/p14.tex`.

### Har bir paragraf tarkibi

- **Bu paragrafda nima bor?** — qisqacha mazmun
- asosiy matn — har bir oraliq qadam bilan
- **Landau tashlab ketgan qadam** — Landau bir jumlada o'tib ketgan hisoblar to'liq
- **Fizik ma'nosi**, **Diqqat!**, **Tarixiy lavha** qutilari
- **Masalalar** — Landau masalalari (o'z so'zlarimiz bilan) va qo'shimcha masalalar, to'liq yechimlar bilan
- **Eslab qoling** — asosiy formulalar
- **O'zingizni sinang** — mustaqil mashqlar

### Mahalliy kompilyatsiya

```
cd tom1-mexanika
pdflatex main.tex && pdflatex main.tex && pdflatex main.tex
```

## Keyingi tomlar

II tom (Maydon nazariyasi) va boshqalar xuddi shu tuzilishda `tom2-…/` papkalarida qo'shiladi.
