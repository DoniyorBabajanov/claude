// Каталог (демо-данные: магазины и цены вымышленные).
// Цены в долларах, на экране пересчитываются в выбранную валюту.

export const RATES = { UZS: 12800, RUB: 92, KZT: 510, USD: 1, EUR: 0.92 };
export const CURRENCY = {
  UZS: { label: "сум", sign: "сум", dec: 0, round: 1000 },
  RUB: { label: "₽", sign: "₽", dec: 0, round: 10 },
  KZT: { label: "₸", sign: "₸", dec: 0, round: 100 },
  USD: { label: "$", sign: "$", dec: 2, round: 1 },
  EUR: { label: "€", sign: "€", dec: 2, round: 1 },
};

export const SHOPS = [
  { id: "s1", name: "Modera", city: "Ташкент", address: "ул. Амира Темура, 15", delivery: { courier: 1, pickup: 0 }, days: 1, rating: 4.7 },
  { id: "s2", name: "Urban Line", city: "Ташкент", address: "ТРЦ Samarqand Darvoza, 2 этаж", delivery: { courier: 2, pickup: 0 }, days: 2, rating: 4.5 },
  { id: "s3", name: "Gentleman Store", city: "Ташкент", address: "ул. Шота Руставели, 41", delivery: { courier: 3, pickup: 0 }, days: 1, rating: 4.8 },
  { id: "s4", name: "Lady Mood", city: "Ташкент", address: "ТЦ Next, 1 этаж", delivery: { courier: 2, pickup: 0 }, days: 2, rating: 4.6 },
  { id: "s5", name: "Online Wear", city: "Доставка по стране", address: "Только онлайн", delivery: { courier: 4, pickup: null }, days: 4, rating: 4.3 },
];

// Палитры цветотипов: цвета, которые «освежают» человека.
export const SEASONS = {
  spring: { name: "Весна", desc: "тёплая, светлая, яркая", colors: ["#F4A261", "#E9C46A", "#88C057", "#4FB0C6", "#F7E1B5", "#C98B5B"] },
  summer: { name: "Лето", desc: "холодная, светлая, приглушённая", colors: ["#9DB4C0", "#B8A9C9", "#E3B5BC", "#7A8B99", "#D7E3EA", "#6C7A89"] },
  autumn: { name: "Осень", desc: "тёплая, глубокая, приглушённая", colors: ["#8B5A2B", "#556B2F", "#B5651D", "#C19A6B", "#7B3F00", "#2F4F4F"] },
  winter: { name: "Зима", desc: "холодная, контрастная, глубокая", colors: ["#0B1F3A", "#1F2A44", "#FFFFFF", "#8B0000", "#2E8B57", "#4B0082"] },
};

// Вещи. g: m/f/u, style: classic/casual/sport/evening, warm: подходит в холод.
// pal: в каких палитрах вещь смотрится лучше всего.
export const ITEMS = [
  // мужские верх
  { id: "m-suit-navy", g: "m", slot: "outer", name: "Костюмный пиджак, тёмно-синий", color: "#1F2A44", style: ["classic", "evening"], pal: ["winter", "summer"], price: 180, warm: 1 },
  { id: "m-suit-char", g: "m", slot: "outer", name: "Пиджак, графит", color: "#36393F", style: ["classic", "evening"], pal: ["winter", "summer", "autumn"], price: 160, warm: 1 },
  { id: "m-blazer-camel", g: "m", slot: "outer", name: "Блейзер, кэмел", color: "#B08454", style: ["classic", "casual"], pal: ["autumn", "spring"], price: 140, warm: 1 },
  { id: "m-coat-wool", g: "m", slot: "outer", name: "Шерстяное пальто, тёмно-серое", color: "#3A3D42", style: ["classic", "casual", "evening"], pal: ["winter", "summer", "autumn"], price: 260, warm: 3 },
  { id: "m-bomber", g: "m", slot: "outer", name: "Бомбер, оливковый", color: "#556B2F", style: ["casual", "sport"], pal: ["autumn", "spring"], price: 95, warm: 2 },
  { id: "m-puffer", g: "m", slot: "outer", name: "Пуховик, чёрный", color: "#111317", style: ["casual", "sport"], pal: ["winter", "summer", "autumn", "spring"], price: 170, warm: 4 },
  { id: "m-shirt-white", g: "m", slot: "top", name: "Рубашка белая, хлопок", color: "#F5F5F2", style: ["classic", "evening"], pal: ["winter", "summer"], price: 45, warm: 0 },
  { id: "m-shirt-blue", g: "m", slot: "top", name: "Рубашка голубая, оксфорд", color: "#A9C4E0", style: ["classic", "casual"], pal: ["summer", "winter"], price: 42, warm: 0 },
  { id: "m-shirt-cream", g: "m", slot: "top", name: "Рубашка кремовая", color: "#EFE4CF", style: ["classic", "casual"], pal: ["autumn", "spring"], price: 42, warm: 0 },
  { id: "m-knit-roll", g: "m", slot: "top", name: "Водолазка, чёрная", color: "#16181C", style: ["casual", "evening", "classic"], pal: ["winter"], price: 55, warm: 1 },
  { id: "m-knit-camel", g: "m", slot: "top", name: "Джемпер, верблюжья шерсть", color: "#C19A6B", style: ["casual", "classic"], pal: ["autumn", "spring"], price: 70, warm: 2 },
  { id: "m-tee-white", g: "m", slot: "top", name: "Футболка белая, плотная", color: "#FAFAFA", style: ["casual", "sport"], pal: ["winter", "summer", "spring"], price: 20, warm: 0 },
  { id: "m-polo-navy", g: "m", slot: "top", name: "Поло, тёмно-синее", color: "#22324F", style: ["casual", "sport"], pal: ["winter", "summer"], price: 35, warm: 0 },
  { id: "m-hoodie", g: "m", slot: "top", name: "Худи, серый меланж", color: "#9A9DA2", style: ["sport", "casual"], pal: ["summer", "winter"], price: 40, warm: 2 },
  // мужские низ
  { id: "m-trousers-navy", g: "m", slot: "bottom", name: "Брюки костюмные, тёмно-синие", color: "#1F2A44", style: ["classic", "evening"], pal: ["winter", "summer"], price: 75, warm: 1 },
  { id: "m-trousers-grey", g: "m", slot: "bottom", name: "Брюки шерстяные, серые", color: "#6B6E73", style: ["classic", "casual"], pal: ["summer", "winter", "autumn"], price: 70, warm: 1 },
  { id: "m-chino-sand", g: "m", slot: "bottom", name: "Чиносы, песочные", color: "#C8B28A", style: ["casual", "classic"], pal: ["autumn", "spring"], price: 45, warm: 0 },
  { id: "m-jeans-dark", g: "m", slot: "bottom", name: "Джинсы, тёмный индиго", color: "#1E2B45", style: ["casual"], pal: ["winter", "summer", "autumn", "spring"], price: 55, warm: 1 },
  { id: "m-jogger", g: "m", slot: "bottom", name: "Джоггеры, чёрные", color: "#1A1A1A", style: ["sport"], pal: ["winter", "summer", "autumn", "spring"], price: 35, warm: 1 },
  // мужская обувь
  { id: "m-oxford", g: "m", slot: "shoes", name: "Оксфорды, чёрная кожа", color: "#0E0E0E", style: ["classic", "evening"], pal: ["winter", "summer", "autumn", "spring"], price: 110, warm: 0 },
  { id: "m-derby-brown", g: "m", slot: "shoes", name: "Дерби, коричневая кожа", color: "#5A3A22", style: ["classic", "casual"], pal: ["autumn", "spring"], price: 95, warm: 0 },
  { id: "m-chelsea", g: "m", slot: "shoes", name: "Челси, замша", color: "#4A3527", style: ["casual", "classic"], pal: ["autumn", "winter"], price: 120, warm: 2 },
  { id: "m-sneaker", g: "m", slot: "shoes", name: "Кеды, белая кожа", color: "#F2F2F2", style: ["casual", "sport"], pal: ["winter", "summer", "autumn", "spring"], price: 65, warm: 0 },
  // мужские аксессуары
  { id: "m-tie-navy", g: "m", slot: "acc", name: "Галстук шёлковый, тёмно-синий в точку", color: "#1B2A52", style: ["classic", "evening"], pal: ["winter", "summer"], price: 30, warm: 0 },
  { id: "m-tie-burgundy", g: "m", slot: "acc", name: "Галстук, бордовый", color: "#6E1423", style: ["classic", "evening"], pal: ["winter", "autumn"], price: 30, warm: 0 },
  { id: "m-belt", g: "m", slot: "acc", name: "Ремень кожаный", color: "#2B1B12", style: ["classic", "casual"], pal: ["autumn", "spring", "winter", "summer"], price: 28, warm: 0 },
  { id: "m-scarf", g: "m", slot: "acc", name: "Шарф кашемировый, серый", color: "#7D8086", style: ["classic", "casual"], pal: ["summer", "winter"], price: 45, warm: 2 },
  // женские
  { id: "f-coat-camel", g: "f", slot: "outer", name: "Пальто, кэмел", color: "#B08454", style: ["classic", "casual"], pal: ["autumn", "spring"], price: 230, warm: 3 },
  { id: "f-coat-black", g: "f", slot: "outer", name: "Пальто, чёрное", color: "#131313", style: ["classic", "evening"], pal: ["winter"], price: 230, warm: 3 },
  { id: "f-blazer-navy", g: "f", slot: "outer", name: "Жакет, тёмно-синий", color: "#1F2A44", style: ["classic"], pal: ["winter", "summer"], price: 120, warm: 1 },
  { id: "f-trench", g: "f", slot: "outer", name: "Тренч, бежевый", color: "#CDB891", style: ["classic", "casual"], pal: ["autumn", "spring", "summer"], price: 160, warm: 1 },
  { id: "f-denim", g: "f", slot: "outer", name: "Джинсовая куртка", color: "#5B7DA8", style: ["casual"], pal: ["summer", "spring"], price: 70, warm: 1 },
  { id: "f-puffer", g: "f", slot: "outer", name: "Пуховик, молочный", color: "#EDE6DA", style: ["casual", "sport"], pal: ["spring", "summer", "autumn"], price: 170, warm: 4 },
  { id: "f-blouse-white", g: "f", slot: "top", name: "Блуза шёлковая, белая", color: "#F7F5F0", style: ["classic", "evening"], pal: ["winter", "summer"], price: 60, warm: 0 },
  { id: "f-blouse-peach", g: "f", slot: "top", name: "Блуза, персиковая", color: "#F4B183", style: ["classic", "casual"], pal: ["spring"], price: 55, warm: 0 },
  { id: "f-knit-rust", g: "f", slot: "top", name: "Свитер, ржавый", color: "#A0522D", style: ["casual"], pal: ["autumn"], price: 65, warm: 2 },
  { id: "f-knit-lav", g: "f", slot: "top", name: "Джемпер, лавандовый", color: "#B8A9C9", style: ["casual", "classic"], pal: ["summer"], price: 60, warm: 2 },
  { id: "f-tee", g: "f", slot: "top", name: "Футболка белая", color: "#FAFAFA", style: ["casual", "sport"], pal: ["winter", "summer", "spring"], price: 18, warm: 0 },
  { id: "f-dress-red", g: "f", slot: "dress", name: "Платье-футляр, рубиновое", color: "#8B0A1A", style: ["evening"], pal: ["winter"], price: 140, warm: 0 },
  { id: "f-dress-emerald", g: "f", slot: "dress", name: "Платье миди, изумрудное", color: "#2E6B4F", style: ["evening", "classic"], pal: ["autumn", "winter"], price: 130, warm: 0 },
  { id: "f-dress-dusty", g: "f", slot: "dress", name: "Платье, пыльная роза", color: "#D8A7A7", style: ["evening", "casual"], pal: ["summer", "spring"], price: 110, warm: 0 },
  { id: "f-trousers", g: "f", slot: "bottom", name: "Брюки палаццо, графит", color: "#3B3E44", style: ["classic", "evening"], pal: ["winter", "summer"], price: 70, warm: 1 },
  { id: "f-skirt-camel", g: "f", slot: "bottom", name: "Юбка миди, кэмел", color: "#B08454", style: ["classic", "casual"], pal: ["autumn", "spring"], price: 60, warm: 0 },
  { id: "f-jeans", g: "f", slot: "bottom", name: "Джинсы прямые", color: "#3D5A80", style: ["casual"], pal: ["summer", "winter", "spring", "autumn"], price: 55, warm: 1 },
  { id: "f-legg", g: "f", slot: "bottom", name: "Леггинсы спортивные", color: "#1A1A1A", style: ["sport"], pal: ["winter", "summer", "autumn", "spring"], price: 30, warm: 1 },
  { id: "f-pumps", g: "f", slot: "shoes", name: "Туфли-лодочки, нюд", color: "#D9B99B", style: ["classic", "evening"], pal: ["spring", "autumn", "summer"], price: 90, warm: 0 },
  { id: "f-pumps-black", g: "f", slot: "shoes", name: "Туфли-лодочки, чёрные", color: "#101010", style: ["classic", "evening"], pal: ["winter"], price: 90, warm: 0 },
  { id: "f-boots", g: "f", slot: "shoes", name: "Ботильоны, коричневые", color: "#5A3A22", style: ["casual", "classic"], pal: ["autumn", "spring"], price: 120, warm: 2 },
  { id: "f-sneaker", g: "f", slot: "shoes", name: "Кроссовки, белые", color: "#F2F2F2", style: ["casual", "sport"], pal: ["winter", "summer", "autumn", "spring"], price: 70, warm: 0 },
  { id: "f-bag", g: "f", slot: "acc", name: "Сумка кожаная", color: "#3B2A20", style: ["classic", "casual", "evening"], pal: ["autumn", "winter", "spring", "summer"], price: 110, warm: 0 },
  { id: "f-scarf", g: "f", slot: "acc", name: "Платок шёлковый", color: "#C9A227", style: ["classic", "casual"], pal: ["autumn", "spring"], price: 35, warm: 0 },
];

export const STYLE_NAMES = { classic: "Деловой", casual: "Повседневный", evening: "Вечерний", sport: "Спортивный" };
