/* ALTSR cabinet i18n — runtime RU -> EN/ES/AR/HI translator.
   Bind-mounted static file (serves live, no rebuild). Bump ?v= in index.html to cache-bust.
   Strategy: exact-match dictionary for standalone labels/sentences + regex patterns for
   dynamic text (time-ago, units, chain·time). Language switch sets `lang` cookie + reload
   so the cabinet re-renders clean RU and we re-translate (no lost-state fragility). */
(function () {
  "use strict";
  var COOKIE = "lang";
  var LANGS = ["ru", "en", "es", "ar", "hi"];
  var RTL = { ar: 1 };
  var CYR = /[Ѐ-ӿ]/;

  // ---- exact dictionary: ru -> {en,es,ar,hi} ----
  var D = {
    // nav / sections
    "Радар": { en: "Radar", es: "Radar", ar: "الرادار", hi: "रडार" },
    "Рынок": { en: "Market", es: "Mercado", ar: "السوق", hi: "मार्केट" },
    "Сигнал": { en: "Signal", es: "Señal", ar: "إشارة", hi: "सिग्नल" },
    "Сигналы": { en: "Signals", es: "Señales", ar: "الإشارات", hi: "सिग्नल" },
    "Сигналов": { en: "Signals", es: "Señales", ar: "الإشارات", hi: "सिग्नल" },
    "Журнал": { en: "Log", es: "Registro", ar: "السجل", hi: "लॉग" },
    "Алерты": { en: "Alerts", es: "Alertas", ar: "التنبيهات", hi: "अलर्ट" },
    "Портфель": { en: "Portfolio", es: "Portafolio", ar: "المحفظة", hi: "पोर्टफोलियो" },
    "Обучение": { en: "Learn", es: "Aprender", ar: "تعلّم", hi: "सीखें" },
    "Профиль": { en: "Profile", es: "Perfil", ar: "الملف الشخصي", hi: "प्रोफ़ाइल" },
    "Аккаунт": { en: "Account", es: "Cuenta", ar: "الحساب", hi: "खाता" },
    "Админ": { en: "Admin", es: "Admin", ar: "المشرف", hi: "एडमिन" },
    "Безопасность": { en: "Security", es: "Seguridad", ar: "الأمان", hi: "सुरक्षा" },
    "Автоторговля": { en: "Autotrading", es: "Autotrading", ar: "التداول الآلي", hi: "ऑटो-ट्रेडिंग" },
    "Интеграции": { en: "Integrations", es: "Integraciones", ar: "التكاملات", hi: "इंटीग्रेशन" },
    "Уведомления": { en: "Notifications", es: "Notificaciones", ar: "الإشعارات", hi: "सूचनाएं" },
    "Подписка · биллинг": { en: "Subscription · billing", es: "Suscripción · facturación", ar: "الاشتراك · الفوترة", hi: "सदस्यता · बिलिंग" },

    // common labels / columns
    "Имя": { en: "Name", es: "Nombre", ar: "الاسم", hi: "नाम" },
    "Сеть": { en: "Network", es: "Red", ar: "الشبكة", hi: "नेटवर्क" },
    "Сети": { en: "Networks", es: "Redes", ar: "الشبكات", hi: "नेटवर्क" },
    "Все сети": { en: "All networks", es: "Todas las redes", ar: "كل الشبكات", hi: "सभी नेटवर्क" },
    "Фонд": { en: "Fund", es: "Fondo", ar: "الصندوق", hi: "फंड" },
    "Риск": { en: "Risk", es: "Riesgo", ar: "المخاطر", hi: "जोखिम" },
    "Вход": { en: "Entry", es: "Entrada", ar: "الدخول", hi: "एंट्री" },
    "Итог": { en: "Total", es: "Total", ar: "الإجمالي", hi: "कुल" },
    "Токен": { en: "Token", es: "Token", ar: "التوكن", hi: "टोकन" },
    "Возраст": { en: "Age", es: "Edad", ar: "العمر", hi: "आयु" },
    "Ликв": { en: "Liq", es: "Liq", ar: "السيولة", hi: "लिक्व" },
    "Ликв.": { en: "Liq.", es: "Liq.", ar: "السيولة", hi: "लिक्व." },
    "Ликвидн.": { en: "Liquidity", es: "Liquidez", ar: "السيولة", hi: "लिक्विडिटी" },
    "Объём 24ч": { en: "24h volume", es: "Volumen 24h", ar: "حجم 24س", hi: "24घं वॉल्यूम" },
    "Оборот": { en: "Turnover", es: "Rotación", ar: "التداول", hi: "टर्नओवर" },
    "Вердикт": { en: "Verdict", es: "Veredicto", ar: "الحكم", hi: "फैसला" },
    "Вердикт · причина": { en: "Verdict · reason", es: "Veredicto · motivo", ar: "الحكم · السبب", hi: "फैसला · कारण" },
    "Доходность": { en: "Return", es: "Rendimiento", ar: "العائد", hi: "रिटर्न" },
    "Граф связей": { en: "Relation graph", es: "Grafo de relaciones", ar: "رسم العلاقات", hi: "संबंध ग्राफ़" },
    "Нейро-граф": { en: "Neuro-graph", es: "Neuro-grafo", ar: "الرسم العصبي", hi: "न्यूरो-ग्राफ़" },
    "Когда": { en: "When", es: "Cuándo", ar: "متى", hi: "कब" },
    "Сейчас": { en: "Now", es: "Ahora", ar: "الآن", hi: "अभी" },
    "Часы": { en: "Hours", es: "Horas", ar: "ساعات", hi: "घंटे" },
    "Минуты": { en: "Minutes", es: "Minutos", ar: "دقائق", hi: "मिनट" },
    "Дни": { en: "Days", es: "Días", ar: "أيام", hi: "दिन" },
    "все": { en: "all", es: "todos", ar: "الكل", hi: "सभी" },
    "новые": { en: "new", es: "nuevos", ar: "جديدة", hi: "नए" },
    "скам": { en: "scam", es: "estafa", ar: "احتيال", hi: "स्कैम" },
    "канал:": { en: "channel:", es: "canal:", ar: "القناة:", hi: "चैनल:" },
    "Сортировка:": { en: "Sort:", es: "Orden:", ar: "الترتيب:", hi: "क्रमबद्ध:" },
    "Уверенность:": { en: "Confidence:", es: "Confianza:", ar: "الثقة:", hi: "विश्वास:" },

    // buttons / actions
    "Купить": { en: "Buy", es: "Comprar", ar: "شراء", hi: "खरीदें" },
    "купить": { en: "buy", es: "comprar", ar: "شراء", hi: "खरीदें" },
    "Закрыть": { en: "Close", es: "Cerrar", ar: "إغلاق", hi: "बंद करें" },
    "Обновить": { en: "Refresh", es: "Actualizar", ar: "تحديث", hi: "रिफ्रेश" },
    "Проверить": { en: "Check", es: "Verificar", ar: "فحص", hi: "जांचें" },
    "Проверить токен": { en: "Check token", es: "Verificar token", ar: "فحص التوكن", hi: "टोकन जांचें" },
    "На радар": { en: "To radar", es: "Al radar", ar: "إلى الرادار", hi: "रडार पर" },
    "Открыть счёт": { en: "Open account", es: "Abrir cuenta", ar: "فتح حساب", hi: "खाता खोलें" },
    "Разблокировать": { en: "Unlock", es: "Desbloquear", ar: "فتح القفل", hi: "अनलॉक" },
    "Разблокировать · Pro": { en: "Unlock · Pro", es: "Desbloquear · Pro", ar: "فتح · Pro", hi: "अनलॉक · Pro" },
    "Экспорт CSV": { en: "Export CSV", es: "Exportar CSV", ar: "تصدير CSV", hi: "CSV निर्यात" },
    "+ Правило": { en: "+ Rule", es: "+ Regla", ar: "+ قاعدة", hi: "+ नियम" },
    "Сохранить правила": { en: "Save rules", es: "Guardar reglas", ar: "حفظ القواعد", hi: "नियम सहेजें" },
    "Сбросить счёт": { en: "Reset account", es: "Restablecer cuenta", ar: "إعادة ضبط الحساب", hi: "खाता रीसेट" },
    "Сбросить бумажный счёт?": { en: "Reset paper account?", es: "¿Restablecer cuenta en papel?", ar: "إعادة ضبط الحساب الورقي؟", hi: "पेपर खाता रीसेट करें?" },

    // status / headings
    "Нет данных.": { en: "No data.", es: "Sin datos.", ar: "لا توجد بيانات.", hi: "कोई डेटा नहीं." },
    "Загрузка…": { en: "Loading…", es: "Cargando…", ar: "جارٍ التحميل…", hi: "लोड हो रहा है…" },
    "Загрузка пользователей…": { en: "Loading users…", es: "Cargando usuarios…", ar: "جارٍ تحميل المستخدمين…", hi: "उपयोगकर्ता लोड हो रहे…" },
    "Основатель": { en: "Founder", es: "Fundador", ar: "المؤسس", hi: "संस्थापक" },
    "Тихие часы": { en: "Quiet hours", es: "Horas de silencio", ar: "ساعات الهدوء", hi: "शांत घंटे" },
    "Дневной кап": { en: "Daily cap", es: "Límite diario", ar: "الحد اليومي", hi: "दैनिक सीमा" },
    "Правила бота": { en: "Bot rules", es: "Reglas del bot", ar: "قواعد البوت", hi: "बॉट नियम" },
    "Бот · статус": { en: "Bot · status", es: "Bot · estado", ar: "البوت · الحالة", hi: "बॉट · स्थिति" },
    "Правила уведомлений": { en: "Notification rules", es: "Reglas de notificación", ar: "قواعد الإشعارات", hi: "सूचना नियम" },
    "не беспокоить": { en: "do not disturb", es: "no molestar", ar: "عدم الإزعاج", hi: "परेशान न करें" },
    "Telegram-бот": { en: "Telegram bot", es: "Bot de Telegram", ar: "بوت تيليجرام", hi: "टेलीग्राम बॉट" },
    "Выдача доступов": { en: "Grant access", es: "Conceder accesos", ar: "منح الصلاحيات", hi: "एक्सेस प्रदान" },
    "Заявки инвесторов": { en: "Investor requests", es: "Solicitudes de inversores", ar: "طلبات المستثمرين", hi: "निवेशक अनुरोध" },
    "Назначь тариф пользователю.": { en: "Assign a plan to the user.", es: "Asigna un plan al usuario.", ar: "عيّن خطة للمستخدم.", hi: "उपयोगकर्ता को प्लान असाइन करें." },
    "Мин. уверенность сигнала, %": { en: "Min. signal confidence, %", es: "Confianza mín. de señal, %", ar: "أدنى ثقة للإشارة، %", hi: "न्यूनतम सिग्नल विश्वास, %" },

    // balances / stats
    "Стартовый баланс": { en: "Starting balance", es: "Saldo inicial", ar: "الرصيد الابتدائي", hi: "शुरुआती बैलेंस" },
    "Бумажные позиции": { en: "Paper positions", es: "Posiciones en papel", ar: "مراكز ورقية", hi: "पेपर पोजीशन" },
    "Закрытые позиции": { en: "Closed positions", es: "Posiciones cerradas", ar: "المراكز المغلقة", hi: "बंद पोजीशन" },
    "Открытые авто-позиции": { en: "Open auto-positions", es: "Posiciones automáticas abiertas", ar: "المراكز الآلية المفتوحة", hi: "खुली ऑटो-पोजीशन" },
    "Открытых авто-позиций": { en: "Open auto-positions", es: "Posiciones automáticas abiertas", ar: "المراكز الآلية المفتوحة", hi: "खुली ऑटो-पोजीशन" },
    "Win-rate · ДЕМО": { en: "Win-rate · DEMO", es: "Tasa de acierto · DEMO", ar: "نسبة الفوز · تجريبي", hi: "जीत-दर · डेमो" },
    "Equity · бумажный": { en: "Equity · paper", es: "Equity · papel", ar: "حقوق الملكية · ورقي", hi: "इक्विटी · पेपर" },
    "Vault equity · ДЕМО": { en: "Vault equity · DEMO", es: "Equity de Vault · DEMO", ar: "حقوق Vault · تجريبي", hi: "Vault इक्विटी · डेमो" },
    "Paper-доходность · ДЕМО": { en: "Paper return · DEMO", es: "Rendimiento en papel · DEMO", ar: "العائد الورقي · تجريبي", hi: "पेपर रिटर्न · डेमो" },
    "Потрачено сегодня": { en: "Spent today", es: "Gastado hoy", ar: "أُنفق اليوم", hi: "आज खर्च" },
    "Исполнено сегодня": { en: "Executed today", es: "Ejecutado hoy", ar: "نُفّذ اليوم", hi: "आज निष्पादित" },
    "PASS сегодня": { en: "PASS today", es: "PASS hoy", ar: "PASS اليوم", hi: "PASS आज" },
    "Закрыто сделок": { en: "Trades closed", es: "Operaciones cerradas", ar: "صفقات مغلقة", hi: "बंद ट्रेड" },
    "Средняя приб. / убыток": { en: "Avg profit / loss", es: "Ganancia / pérdida media", ar: "متوسط الربح / الخسارة", hi: "औसत लाभ / हानि" },
    "Свободно / позиций": { en: "Free / positions", es: "Libre / posiciones", ar: "متاح / مراكز", hi: "मुक्त / पोजीशन" },
    "свободно": { en: "free", es: "libre", ar: "متاح", hi: "मुक्त" },
    "Сумма входа": { en: "Entry amount", es: "Monto de entrada", ar: "مبلغ الدخول", hi: "एंट्री राशि" },
    "Как пополнить портфель": { en: "How to fund the portfolio", es: "Cómo financiar el portafolio", ar: "كيفية تمويل المحفظة", hi: "पोर्टफोलियो में फंड कैसे जोड़ें" },

    // radar / universe
    "Открой весь радар": { en: "Open the full radar", es: "Abre el radar completo", ar: "افتح الرادار كاملاً", hi: "पूरा रडार खोलें" },
    "Масштаб вселенной:": { en: "Universe scale:", es: "Escala del universo:", ar: "نطاق الكون:", hi: "ब्रह्मांड पैमाना:" },
    "Авто-трейд · Vault": { en: "Auto-trade · Vault", es: "Auto-trade · Vault", ar: "تداول آلي · Vault", hi: "ऑटो-ट्रेड · Vault" },
    "Автотрейд на бумаге": { en: "Auto-trade on paper", es: "Auto-trade en papel", ar: "تداول آلي ورقي", hi: "पेपर पर ऑटो-ट्रेड" },
    "Нейро-радар · захват монет": { en: "Neuro-radar · coin capture", es: "Neuro-radar · captura de monedas", ar: "رادار عصبي · التقاط العملات", hi: "न्यूरो-रडार · कॉइन कैप्चर" },
    "Singularity · золотой Vault": { en: "Singularity · golden Vault", es: "Singularity · Vault dorado", ar: "Singularity · القبو الذهبي", hi: "Singularity · गोल्डन Vault" },
    "Топ ранних кандидатов": { en: "Top early candidates", es: "Mejores candidatos tempranos", ar: "أفضل المرشحين المبكرين", hi: "शीर्ष शुरुआती उम्मीदवार" },
    "Лента токенов · вердикт и причина": { en: "Token feed · verdict & reason", es: "Feed de tokens · veredicto y motivo", ar: "موجز التوكنات · الحكم والسبب", hi: "टोकन फ़ीड · फैसला और कारण" },
    "Поиск токена в ленте…": { en: "Search token in feed…", es: "Buscar token en el feed…", ar: "ابحث عن توكن في الموجز…", hi: "फ़ीड में टोकन खोजें…" },
    "Observer · ручной невод": { en: "Observer · manual net", es: "Observer · red manual", ar: "Observer · شبكة يدوية", hi: "ऑब्ज़र्वर · मैनुअल नेट" },
    "Operator · реки монет": { en: "Operator · coin rivers", es: "Operator · ríos de monedas", ar: "Operator · أنهار العملات", hi: "ऑपरेटर · कॉइन रिवर" },
    "ручной невод": { en: "manual net", es: "red manual", ar: "شبكة يدوية", hi: "मैनुअल नेट" },
    "Категории пока пустые.": { en: "Categories are empty for now.", es: "Las categorías están vacías por ahora.", ar: "الفئات فارغة حالياً.", hi: "श्रेणियां अभी खाली हैं." },

    // scam / checks
    "🛡 Проверка токена на скам": { en: "🛡 Token scam check", es: "🛡 Verificación de estafa del token", ar: "🛡 فحص التوكن للاحتيال", hi: "🛡 टोकन स्कैम जांच" },
    "Анти-скам проверки пройдены": { en: "Anti-scam checks passed", es: "Verificaciones anti-estafa superadas", ar: "تم اجتياز فحوصات مكافحة الاحتيال", hi: "एंटी-स्कैम जांच पास" },
    "Все проверки пройдены": { en: "All checks passed", es: "Todas las verificaciones superadas", ar: "تم اجتياز كل الفحوصات", hi: "सभी जांच पास" },
    "прошёл проверки": { en: "passed checks", es: "superó las verificaciones", ar: "اجتاز الفحوصات", hi: "जांच पास की" },
    "прошли все гейты входа": { en: "passed all entry gates", es: "superó todas las puertas de entrada", ar: "اجتاز كل بوابات الدخول", hi: "सभी एंट्री गेट पास" },
    "нужна ручная проверка": { en: "manual review needed", es: "requiere revisión manual", ar: "تحتاج مراجعة يدوية", hi: "मैनुअल समीक्षा चाहिए" },
    "Проверка не завершена": { en: "Check incomplete", es: "Verificación incompleta", ar: "الفحص غير مكتمل", hi: "जांच अधूरी" },
    "Часть проверок не подтверждена": { en: "Some checks unconfirmed", es: "Algunas verificaciones sin confirmar", ar: "بعض الفحوصات غير مؤكدة", hi: "कुछ जांच अपुष्ट" },
    "REVIEW — часть проверок не подтверждена.": { en: "REVIEW — some checks unconfirmed.", es: "REVIEW — algunas verificaciones sin confirmar.", ar: "REVIEW — بعض الفحوصات غير مؤكدة.", hi: "REVIEW — कुछ जांच अपुष्ट." },
    "LP-lock не подтверждён": { en: "LP-lock not confirmed", es: "LP-lock no confirmado", ar: "قفل السيولة غير مؤكد", hi: "LP-lock अपुष्ट" },
    "Mint authority активен": { en: "Mint authority active", es: "Mint authority activo", ar: "صلاحية السك نشطة", hi: "मिंट अथॉरिटी सक्रिय" },
    "Помечен как скам-токен": { en: "Flagged as scam token", es: "Marcado como token estafa", ar: "موسوم كتوكن احتيال", hi: "स्कैम टोकन चिह्नित" },
    "Обнаружен honeypot": { en: "Honeypot detected", es: "Honeypot detectado", ar: "تم رصد honeypot", hi: "हनीपॉट मिला" },
    "Высокий риск · отброшен": { en: "High risk · dropped", es: "Alto riesgo · descartado", ar: "مخاطر عالية · مرفوض", hi: "उच्च जोखिम · हटाया" },
    "Высокий риск — вероятно небезопасен": { en: "High risk — likely unsafe", es: "Alto riesgo — probablemente inseguro", ar: "مخاطر عالية — غالباً غير آمن", hi: "उच्च जोखिम — संभवतः असुरक्षित" },
    "LP locked · контракт верифицирован": { en: "LP locked · contract verified", es: "LP bloqueado · contrato verificado", ar: "السيولة مقفلة · العقد موثّق", hi: "LP लॉक · कॉन्ट्रैक्ट सत्यापित" },
    "LP locked · Mint revoked · не honeypot": { en: "LP locked · Mint revoked · not honeypot", es: "LP bloqueado · Mint revocado · no honeypot", ar: "السيولة مقفلة · إلغاء السك · ليس honeypot", hi: "LP लॉक · मिंट रद्द · हनीपॉट नहीं" },

    // telegram / alerts
    "Ждём подтверждения в Telegram…": { en: "Waiting for confirmation in Telegram…", es: "Esperando confirmación en Telegram…", ar: "بانتظار التأكيد في تيليجرام…", hi: "टेलीग्राम में पुष्टि की प्रतीक्षा…" },
    "Открываю Telegram…": { en: "Opening Telegram…", es: "Abriendo Telegram…", ar: "جارٍ فتح تيليجرام…", hi: "टेलीग्राम खोल रहे…" },
    "✈️ Личные Telegram-алерты": { en: "✈️ Personal Telegram alerts", es: "✈️ Alertas personales de Telegram", ar: "✈️ تنبيهات تيليجرام الشخصية", hi: "✈️ निजी टेलीग्राम अलर्ट" },
    "Авто-трейд 24/7 и личные Telegram-алерты.": { en: "24/7 auto-trade and personal Telegram alerts.", es: "Auto-trade 24/7 y alertas personales de Telegram.", ar: "تداول آلي 24/7 وتنبيهات تيليجرام شخصية.", hi: "24/7 ऑटो-ट्रेड और निजी टेलीग्राम अलर्ट." },
    "личная привязка в ЛС · Autonomous": { en: "personal DM link · Autonomous", es: "vínculo personal por MD · Autonomous", ar: "ربط شخصي في الخاص · Autonomous", hi: "निजी DM लिंक · Autonomous" },
    "Личная привязка Telegram доступна на Autonomous": { en: "Personal Telegram link available on Autonomous", es: "Vínculo personal de Telegram disponible en Autonomous", ar: "ربط تيليجرام الشخصي متاح على Autonomous", hi: "निजी टेलीग्राम लिंक Autonomous पर उपलब्ध" },

    // plans / upsell
    "Оформить Pro — $49": { en: "Get Pro — $49", es: "Obtener Pro — $49", ar: "احصل على Pro — $49", hi: "Pro लें — $49" },
    "Оформить Autonomous — $89": { en: "Get Autonomous — $89", es: "Obtener Autonomous — $89", ar: "احصل على Autonomous — $89", hi: "Autonomous लें — $89" },
    "Раздел доступен на": { en: "Section available on", es: "Sección disponible en", ar: "القسم متاح على", hi: "अनुभाग उपलब्ध" },
    "Полная лента, все сети и история доступны на Pro.": { en: "Full feed, all networks and history available on Pro.", es: "Feed completo, todas las redes e historial disponibles en Pro.", ar: "الموجز الكامل وكل الشبكات والسجل متاحة على Pro.", hi: "पूरी फ़ीड, सभी नेटवर्क और इतिहास Pro पर." },
    "Pro — полная лента, история и Token Intelligence.": { en: "Pro — full feed, history and Token Intelligence.", es: "Pro — feed completo, historial y Token Intelligence.", ar: "Pro — الموجز الكامل والسجل وToken Intelligence.", hi: "Pro — पूरी फ़ीड, इतिहास और Token Intelligence." },
    "Полный радар, все сигналы, история и Token Intelligence.": { en: "Full radar, all signals, history and Token Intelligence.", es: "Radar completo, todas las señales, historial y Token Intelligence.", ar: "رادار كامل وكل الإشارات والسجل وToken Intelligence.", hi: "पूरा रडार, सभी सिग्नल, इतिहास और Token Intelligence." },
    "Pro — полную ленту, историю и Token Intelligence. Платные тарифы действуют заданное число дней, Free — бессрочно.": { en: "Pro — full feed, history and Token Intelligence. Paid plans run for a set number of days, Free — forever.", es: "Pro — feed completo, historial y Token Intelligence. Los planes de pago duran un número fijo de días, Free — para siempre.", ar: "Pro — الموجز الكامل والسجل وToken Intelligence. تدوم الخطط المدفوعة عدداً محدداً من الأيام، Free — دائماً.", hi: "Pro — पूरी फ़ीड, इतिहास और Token Intelligence. सशुल्क प्लान तय दिनों तक चलते हैं, Free — हमेशा के लिए." },
    "Autonomous открывает автоторговлю и личный Telegram,": { en: "Autonomous unlocks autotrading and personal Telegram,", es: "Autonomous desbloquea el autotrading y Telegram personal,", ar: "يفتح Autonomous التداول الآلي وتيليجرام الشخصي،", hi: "Autonomous ऑटो-ट्रेडिंग और निजी टेलीग्राम खोलता है," },
    "Все монеты, авто-сигналы и Telegram-алерты.": { en: "All coins, auto-signals and Telegram alerts.", es: "Todas las monedas, auto-señales y alertas de Telegram.", ar: "كل العملات والإشارات الآلية وتنبيهات تيليجرام.", hi: "सभी कॉइन, ऑटो-सिग्नल और टेलीग्राम अलर्ट." },
    "Автономное ядро: дроны свозят монеты в Vault, авто-трейд 24/7 и личные алерты.": { en: "Autonomous core: drones haul coins into the Vault, 24/7 auto-trade and personal alerts.", es: "Núcleo autónomo: drones llevan monedas al Vault, auto-trade 24/7 y alertas personales.", ar: "النواة المستقلة: طائرات تنقل العملات إلى Vault، تداول آلي 24/7 وتنبيهات شخصية.", hi: "ऑटोनॉमस कोर: ड्रोन कॉइन Vault में लाते हैं, 24/7 ऑटो-ट्रेड और निजी अलर्ट." },
    "Нейро-ядро ALTSR просеивает новые токены в реальном времени.": { en: "ALTSR's neuro-core sifts new tokens in real time.", es: "El neuro-núcleo de ALTSR filtra nuevos tokens en tiempo real.", ar: "النواة العصبية لـ ALTSR تغربل التوكنات الجديدة في الوقت الفعلي.", hi: "ALTSR का न्यूरो-कोर नए टोकन रियल-टाइम में छानता है." },
    "Базовый радар: свежие токены и проверки. Лимит 3 сигнала в день.": { en: "Basic radar: fresh tokens and checks. Limit 3 signals per day.", es: "Radar básico: tokens nuevos y verificaciones. Límite de 3 señales al día.", ar: "رادار أساسي: توكنات جديدة وفحوصات. الحد 3 إشارات يومياً.", hi: "बेसिक रडार: नए टोकन और जांच. सीमा 3 सिग्नल प्रतिदिन." },
    "Бумажный счёт ещё не открыт. Откройте его в": { en: "Paper account not opened yet. Open it in", es: "La cuenta en papel aún no está abierta. Ábrela en", ar: "الحساب الورقي لم يُفتح بعد. افتحه في", hi: "पेपर खाता अभी नहीं खुला. इसे यहां खोलें" },
    "Ваш бумажный счёт — с нуля": { en: "Your paper account — from scratch", es: "Tu cuenta en papel — desde cero", ar: "حسابك الورقي — من الصفر", hi: "आपका पेपर खाता — शुरू से" },

    // disclaimers / honesty
    "Можно начать и с $0 — тогда счёт пустой, пополните позже. Числа условные · не инвест-совет.": { en: "You can start with $0 — then the account is empty, top up later. Figures are illustrative · not investment advice.", es: "Puedes empezar con $0 — entonces la cuenta está vacía, recarga después. Cifras ilustrativas · no es asesoramiento de inversión.", ar: "يمكنك البدء بـ $0 — عندها يكون الحساب فارغاً، أضف لاحقاً. الأرقام توضيحية · ليست نصيحة استثمارية.", hi: "आप $0 से शुरू कर सकते हैं — तब खाता खाली रहता है, बाद में जोड़ें. आंकड़े केवल उदाहरण · निवेश सलाह नहीं." },
    "Вставьте адрес контракта — проверим honeypot, налоги, mint/authority, концентрацию холдеров и LP-lock.": { en: "Paste the contract address — we'll check honeypot, taxes, mint/authority, holder concentration and LP-lock.", es: "Pega la dirección del contrato — revisaremos honeypot, impuestos, mint/authority, concentración de holders y LP-lock.", ar: "الصق عنوان العقد — سنفحص honeypot والضرائب وmint/authority وتركّز الحائزين وقفل السيولة.", hi: "कॉन्ट्रैक्ट पता पेस्ट करें — हम honeypot, टैक्स, mint/authority, होल्डर सांद्रता और LP-lock जांचेंगे." },
    "Пока нет данных для раздела — радар пополняет базу, зайдите чуть позже.": { en: "No data for this section yet — the radar is building its base, check back soon.", es: "Aún no hay datos para esta sección — el radar está construyendo su base, vuelve pronto.", ar: "لا توجد بيانات لهذا القسم بعد — الرادار يبني قاعدته، عد قريباً.", hi: "इस अनुभाग के लिए अभी डेटा नहीं — रडार अपना आधार बना रहा है, जल्द देखें." },
    "Реальные ончейн-свечи. Движение цены токена — не прибыль и не обещание.": { en: "Real on-chain candles. Token price movement — not profit, not a promise.", es: "Velas on-chain reales. Movimiento del precio del token — no es ganancia ni promesa.", ar: "شموع on-chain حقيقية. حركة سعر التوكن — ليست ربحاً ولا وعداً.", hi: "असली ऑन-चेन कैंडल. टोकन मूल्य गति — लाभ नहीं, वादा नहीं." },
    "Сейчас ни одна монета не проходит все гейты — радар ждёт раннего входа по условиям.": { en: "No coin passes all gates right now — the radar is waiting for an early entry by conditions.", es: "Ninguna moneda pasa todas las puertas ahora — el radar espera una entrada temprana por condiciones.", ar: "لا توجد عملة تجتاز كل البوابات الآن — الرادار ينتظر دخولاً مبكراً حسب الشروط.", hi: "अभी कोई कॉइन सभी गेट पास नहीं करता — रडार शर्तों के अनुसार शुरुआती एंट्री का इंतज़ार कर रहा है." },
    "⚠️ Честная сводка: это бумажная симуляция. Прошлые результаты ≠ будущие. Большинство новых токенов обнуляются — поэтому и нужен радар.": { en: "⚠️ Honest summary: this is a paper simulation. Past results ≠ future. Most new tokens go to zero — that's why you need the radar.", es: "⚠️ Resumen honesto: esto es una simulación en papel. Resultados pasados ≠ futuros. La mayoría de los tokens nuevos van a cero — por eso necesitas el radar.", ar: "⚠️ ملخص صادق: هذه محاكاة ورقية. النتائج السابقة ≠ المستقبلية. معظم التوكنات الجديدة تؤول إلى الصفر — لذلك تحتاج الرادار.", hi: "⚠️ ईमानदार सारांश: यह पेपर सिमुलेशन है. पिछले परिणाम ≠ भविष्य. अधिकांश नए टोकन शून्य हो जाते हैं — इसीलिए रडार चाहिए." },
    "🛡️ LIVE-исполнение реальными деньгами ВЫКЛЮЧЕНО. Бот торгует только на бумажном счёте (симуляция) — реальная торговля включается после аудита и юр-модели.": { en: "🛡️ LIVE execution with real money is OFF. The bot trades only on a paper account (simulation) — real trading turns on after an audit and legal model.", es: "🛡️ La ejecución LIVE con dinero real está DESACTIVADA. El bot opera solo en una cuenta en papel (simulación) — el trading real se activa tras una auditoría y un modelo legal.", ar: "🛡️ تنفيذ LIVE بأموال حقيقية مُطفأ. يتداول البوت على حساب ورقي فقط (محاكاة) — يُفعّل التداول الحقيقي بعد التدقيق والنموذج القانوني.", hi: "🛡️ असली पैसे से LIVE निष्पादन बंद है. बॉट केवल पेपर खाते (सिमुलेशन) पर ट्रेड करता है — असली ट्रेडिंग ऑडिट और कानूनी मॉडल के बाद चालू होगी." },
    "ПРОТОТИП · личный кабинет · переключай тариф внизу": { en: "PROTOTYPE · dashboard · switch plan below", es: "PROTOTIPO · panel · cambia el plan abajo", ar: "نموذج أولي · لوحة التحكم · بدّل الخطة أدناه", hi: "प्रोटोटाइप · डैशबोर्ड · नीचे प्लान बदलें" },
    "живые данные · ДЕМО-счёт": { en: "live data · DEMO account", es: "datos en vivo · cuenta DEMO", ar: "بيانات حية · حساب تجريبي", hi: "लाइव डेटा · डेमो खाता" },

    // misc chips
    "⚡ Сигналы BUY": { en: "⚡ BUY signals", es: "⚡ Señales BUY", ar: "⚡ إشارات شراء", hi: "⚡ BUY सिग्नल" },
    "ALTSR — радар": { en: "ALTSR — radar", es: "ALTSR — radar", ar: "ALTSR — رادار", hi: "ALTSR — रडार" },
    "🔒 Ещё": { en: "🔒 More", es: "🔒 Más", ar: "🔒 المزيد", hi: "🔒 और" },
    "🔒 Ещё 30+ монет скрыто": { en: "🔒 30+ more coins hidden", es: "🔒 30+ monedas más ocultas", ar: "🔒 أكثر من 30 عملة مخفية", hi: "🔒 30+ और कॉइन छिपे" },
    "График временно недоступен.": { en: "Chart temporarily unavailable.", es: "Gráfico temporalmente no disponible.", ar: "الرسم البياني غير متاح مؤقتاً.", hi: "चार्ट अस्थायी रूप से अनुपلब्ध." },
    "ДЕМО": { en: "DEMO", es: "DEMO", ar: "تجريبي", hi: "डेमो" },
    "Сканирование рынка": { en: "Market scanning", es: "Escaneo del mercado", ar: "مسح السوق", hi: "मार्केट स्कैन" },
    "Дневной стоп / лимит": { en: "Daily stop / limit", es: "Stop / límite diario", ar: "إيقاف / حد يومي", hi: "दैनिक स्टॉप / सीमा" },
    "сигналов — без лимита на Pro": { en: "signals — unlimited on Pro", es: "señales — sin límite en Pro", ar: "إشارات — بلا حد على Pro", hi: "सिग्नल — Pro पर असीमित" },
    "монет в универсе": { en: "coins in universe", es: "monedas en el universo", ar: "عملات في الكون", hi: "ब्रह्मांड में कॉइन" },
    "токенов/24ч · ДЕМО": { en: "tokens/24h · DEMO", es: "tokens/24h · DEMO", ar: "توكن/24س · تجريبي", hi: "टोकन/24घं · डेमो" },
    "Автотрейд на бумаге · ДЕМО": { en: "Auto-trade on paper · DEMO", es: "Auto-trade en papel · DEMO", ar: "تداول آلي ورقي · تجريبي", hi: "पेपर पर ऑटो-ट्रेड · डेमो" }
  };

  // ---- regex patterns for dynamic text ----
  function nUnit(n, l, kind) {
    var U = {
      min: { en: "min", es: "min", ar: "د", hi: "मिनट" },
      h: { en: "h", es: "h", ar: "س", hi: "घं" }
    }[kind];
    return n + " " + U[l];
  }
  var PAT = [
    { re: /^(\d+)\s*мин назад$/, f: function (m, l) { return { en: m[1] + " min ago", es: "hace " + m[1] + " min", ar: "قبل " + m[1] + " د", hi: m[1] + " मिनट पहले" }[l]; } },
    { re: /^(\d+)\s*мин назад · авто-вход исполнен$/, f: function (m, l) { return { en: m[1] + " min ago · auto-entry executed", es: "hace " + m[1] + " min · auto-entrada ejecutada", ar: "قبل " + m[1] + " د · نُفّذ الدخول الآلي", hi: m[1] + " मिनट पहले · ऑटो-एंट्री निष्पादित" }[l]; } },
    { re: /^(\d+)\s*сделок$/, f: function (m, l) { return { en: m[1] + " trades", es: m[1] + " operaciones", ar: m[1] + " صفقة", hi: m[1] + " ट्रेड" }[l]; } },
    { re: /^(\S+)\s*·\s*(\d+)\s*мин$/, f: function (m, l) { return m[1] + " · " + nUnit(m[2], l, "min"); } },
    { re: /^(\d+)\s*ч$/, f: function (m, l) { return nUnit(m[1], l, "h"); } },
    { re: /^(\d+)\s*мин$/, f: function (m, l) { return nUnit(m[1], l, "min"); } },
    { re: /^(.+?)\s*·\s*купить$/, f: function (m, l) { return m[1] + " · " + { en: "buy", es: "comprar", ar: "شراء", hi: "खरीदें" }[l]; } },
    { re: /^\+?\s*сигналов — без лимита на Pro$/, f: function (m, l) { return { en: "+ signals — unlimited on Pro", es: "+ señales — sin límite en Pro", ar: "+ إشارات — بلا حد على Pro", hi: "+ सिग्नल — Pro पर असीमित" }[l]; } }
  ];

  // ---- translation core ----
  function norm(s) { return s.replace(/\s+/g, " ").trim(); }
  function lookup(key, l) {
    var d = D[key];
    if (d && d[l]) return d[l];
    for (var i = 0; i < PAT.length; i++) { var mm = key.match(PAT[i].re); if (mm) { var r = PAT[i].f(mm, l); if (r) return r; } }
    // retry after stripping a leading decoration (· or +)
    var m2 = key.match(/^([·+]\s*)(.+)$/);
    if (m2) { var inner = lookup(m2[2], l); if (inner != null) return m2[1] + inner; }
    return null;
  }
  function translateText(node, l) {
    var raw = node.nodeValue;
    if (!raw || !CYR.test(raw)) return;
    var s = norm(raw);
    var t = lookup(s, l);
    if (t != null) node.nodeValue = raw.replace(s, t);
  }
  var ATTRS = ["placeholder", "title", "aria-label"];
  function translateAttrs(el, l) {
    for (var i = 0; i < ATTRS.length; i++) {
      var v = el.getAttribute && el.getAttribute(ATTRS[i]);
      if (v && CYR.test(v)) { var t = lookup(norm(v), l); if (t != null) el.setAttribute(ATTRS[i], t); }
    }
  }
  function walk(root, l) {
    if (l === "ru") return;
    if (root.nodeType === 1) translateAttrs(root, l);
    var tw = document.createTreeWalker(root, NodeFilter.SHOW_TEXT, {
      acceptNode: function (n) {
        var p = n.parentNode;
        if (p && (p.nodeName === "SCRIPT" || p.nodeName === "STYLE")) return NodeFilter.FILTER_REJECT;
        return CYR.test(n.nodeValue) ? NodeFilter.FILTER_ACCEPT : NodeFilter.FILTER_REJECT;
      }
    });
    var n, list = []; while (n = tw.nextNode()) list.push(n);
    list.forEach(function (x) { translateText(x, l); });
    if (root.querySelectorAll) root.querySelectorAll("[placeholder],[title],[aria-label]").forEach(function (el) { translateAttrs(el, l); });
  }

  // ---- cookie / geo ----
  function getCookie() { var m = document.cookie.match(/(?:^|; )lang=([^;]+)/); var l = m ? decodeURIComponent(m[1]) : ""; return LANGS.indexOf(l) >= 0 ? l : null; }
  function setCookie(l) { document.cookie = COOKIE + "=" + l + ";path=/;max-age=31536000;samesite=lax"; }
  var GEO = {
    ru: ["RU", "BY", "KZ", "KG", "UA"],
    es: ["ES", "MX", "AR", "CO", "CL", "PE", "VE", "EC", "GT", "CU", "BO", "DO", "HN", "PY", "SV", "NI", "CR", "PA", "UY", "PR"],
    ar: ["SA", "AE", "EG", "DZ", "IQ", "MA", "SD", "SY", "YE", "TN", "JO", "LY", "LB", "PS", "OM", "KW", "QA", "BH", "MR"],
    hi: ["IN"]
  };
  function geoLang() {
    return fetch("https://ipapi.co/country/", { cache: "no-store" }).then(function (r) { return r.text(); }).then(function (c) {
      c = (c || "").trim().toUpperCase();
      for (var k in GEO) if (GEO[k].indexOf(c) >= 0) return k;
      return "en";
    }).catch(function () { return "en"; });
  }

  // ---- language switcher UI ----
  function buildSwitcher(active) {
    if (document.getElementById("cab-langsw")) return;
    var names = { ru: "RU", en: "EN", es: "ES", ar: "AR", hi: "HI" };
    var box = document.createElement("div");
    box.id = "cab-langsw";
    box.setAttribute("dir", "ltr");
    box.style.cssText = "position:fixed;top:8px;right:8px;z-index:99999;display:flex;gap:4px;background:rgba(10,14,30,.82);backdrop-filter:blur(8px);border:1px solid rgba(130,150,210,.25);border-radius:10px;padding:4px";
    LANGS.forEach(function (l) {
      var b = document.createElement("button");
      b.textContent = names[l];
      b.style.cssText = "font:600 11px/1 system-ui,sans-serif;cursor:pointer;border:0;border-radius:6px;padding:5px 7px;color:" + (l === active ? "#0a0e1e" : "#aab6e0") + ";background:" + (l === active ? "#67E8F9" : "transparent");
      b.onclick = function () { setCookie(l); try { localStorage.setItem("altsr_lang_manual", "1"); } catch (e) {} location.reload(); };
      box.appendChild(b);
    });
    document.body.appendChild(box);
  }

  // ---- apply ----
  function apply(l) {
    document.documentElement.setAttribute("lang", l);
    document.documentElement.setAttribute("dir", RTL[l] ? "rtl" : "ltr");
    walk(document.body, l);
    buildSwitcher(l);
    var mo = new MutationObserver(function (muts) {
      if (l === "ru") return;
      muts.forEach(function (m) {
        for (var i = 0; i < m.addedNodes.length; i++) {
          var nd = m.addedNodes[i];
          if (nd.nodeType === 3) translateText(nd, l);
          else if (nd.nodeType === 1) walk(nd, l);
        }
        if (m.type === "characterData" && nd) {}
      });
    });
    mo.observe(document.body, { childList: true, subtree: true, characterData: true });
  }

  function start() {
    var l = getCookie();
    if (l) { apply(l); return; }
    var manual = false; try { manual = !!localStorage.getItem("altsr_lang_manual"); } catch (e) {}
    if (manual) { apply("en"); setCookie("en"); return; }
    // first visit, no choice: geo-detect, default EN
    geoLang().then(function (gl) { setCookie(gl); try { localStorage.setItem("altsr_geo_done", "1"); } catch (e) {} apply(gl); });
  }

  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", start);
  else start();
})();
