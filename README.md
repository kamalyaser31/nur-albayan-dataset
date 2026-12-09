# داتا سيت نور البيان

نصُّ كتاب «نور البيان لتعليم القراءة وترتيل القرآن» (الطبعة الخامسة، جمع طارق السعيد) بيانات مفتوحة البنية، مطابقةً للمطبوع حرفاً وضبطاً ولوناً، يقرؤها أي برنامج وأي خط، ومعها واجهة تعرض الصفحات كما طُبعت.

> **الحالة:** الإصدار 1.0: أرقام البطاقات ثابتة منه فصاعداً، ومعه حزمة `nur-bayan` يضعها المبرمج في موقعه فيعرض البطاقات بخطوطها وألوانها كما في الواجهة. حُوّلت صفحات الكتاب 8-95 وقوبلت بالشاهدين ورُوجعت على الصور، وبقيت مواضع تُراجع على النسخة الورقية فتُصحَّح في إصدار لاحق دون تغيير الأرقام؛ وواجهة العرض ترسم كل بطاقة وكل علامة بلونها، وتُفتح على الويب: [kamalyaser31.github.io/nur-albayan-dataset/viewer/](https://kamalyaser31.github.io/nur-albayan-dataset/viewer/). والخطة في [plan.md](plan.md).

## الغاية

- نص واحد موثوق للكتاب تبني عليه التطبيقات والألعاب والأبحاث، دون أن ينقل كل مشروع النص من جديد.
- كل بطاقة (كلمة أو مثال أو مقطع) لها رقم ثابت لا يتغير بعد 1.0، فيشير إليها أي مشروع بعينها.
- الكتاب هو المرجع: الفحص الآلي يكشف الفرق عن المصحف ولا يغيّر كلمة، وكل تعديل محفوظ في تاريخ git بقيمته القديمة وسببه.

## المحتوى

| الملف | ما فيه |
| --- | --- |
| [plan.md](plan.md) | خطة البناء وقراراتها |
| [normalization.md](normalization.md) | الرموز المسموحة، ومعاملة الكاشيدة، وقاعدة التوحيد عند المقارنة |
| [status.csv](status.csv) | حالة كل صفحة من الـ95: التحويل (تمّ)، والمراجعة على الصورة، وعلى المصحف، ومن شيخ |
| [errata.csv](errata.csv) | أخطاء الكتاب المطبعية؛ تُسجَّل هنا ويبقى النص كما طُبع |
| [pages/](pages) | صفحة لكل ملف (`008.json` إلى `095.json`): رأس الصفحة، وأقسامها، وبطاقاتها برقمها الثابت ونصها ورسمها ونوعها (A مثال قرآني، B1 كلمة قرآنية، C حروف ومقاطع، D إملائي ونثر) وألوانها حرفاً حرفاً |
| [exports/items.csv](exports/items.csv) | كل البطاقات في جدول واحد لغير المبرمجين، والألوان فيه مختصرة (من-إلى:نوع:لون) |
| [quran-refs.csv](quran-refs.csv) | مواضع النوعين A وB1 في المصحف: مستوى المطابقة (`exact` أو `normalized` أو `waqf` أو `marks` أو `spelling` أو `none`)، وعدد المواضع، والمراجع (سورة:آية)، ونص المصحف، والفرق بأكواده، وعمود `decision` لقرار المراجع |
| [review.csv](review.csv) | حالة كل بطاقة بالشاهدين: `agree`، أو `differ_html`، أو `not_in_mushaf`، أو `mushaf_spelling` أو `mushaf_marks` أو `mushaf_waqf`، أو `no_witness`؛ وعمود `verified` لما راجعه إنسان. وهي قائمة عمل المراجعة |
| [scripts/edit_card.py](scripts/edit_card.py) | تصحيح بطاقة في `pages/` مباشرة، وهي مصدر البيانات: لون حرف أو مدى (`colour`)، أو النص بطوله أو بحذف حروف فتبقى الألوان على حروفها (`text`)، أو حقل (`set`)، أو خيار قسم (`section`)؛ مثاله: `python scripts/edit_card.py colour p034-r02-i1 0 blue` |
| [scripts/export_items.py](scripts/export_items.py) | يكتب `exports/items.csv` من `pages/`؛ يُشغَّل بعد كل تصحيح |
| [run_tests.py](run_tests.py) | فحوص البيانات وأداة التصحيح: عدد البطاقات وتفرّد أرقامها وثباتها على `card-ids.txt`، والحروف المسموحة، ولا كاشيدة إلا ما أبقاه `normalization.md`، ولا علامة مكررة على حرف، ووقوع كل لون على حرفه وفي لوحة الألوان، وحدود الأشكال والخلايا، وحذف الحروف مع إزاحة الألوان، ومطابقة الحزمة للبيانات وبصماتها |
| [card-ids.txt](card-ids.txt) | أرقام البطاقات الـ2262 كما ثبتت في 1.0؛ لا يتغير إلا بقرار |
| [scripts/compare.py](scripts/compare.py) | يكتب `review.csv` و`quran-refs.csv` من الشاهدين دون تغيير نص: `python scripts/compare.py` (المسارات في `config.local.ini` أو `--html` و`--mushaf`)، و`--pages 43-46` لصفحات بعينها |
| [archive/](archive) | المحوّل القديم من `seed/book` (`convert.py`) وملفات التصحيح التي كان يطبّقها (`changes.csv` و`section-options.csv` و`colour-changes.csv`)، محفوظة لأسباب كل تصحيح؛ ثُبّتت البيانات في `pages/` في 2026-12-08 فلا تُشغَّل |
| [scripts/patterns.py](scripts/patterns.py) | نمط ألوان كل قسم في سطر (ألوان الحروف، ولون حركات الحروف السوداء)، لمقابلته بصورة الصفحة |
| [viewer/index.html](viewer/index.html) | واجهة العرض: بطاقات كل صفحة كما طُبعت، بخطها وألوانها وإطاراتها، تُفتح من القرص مباشرة، ومعها خيار إظهار أرقام البطاقات للمراجعة |
| [viewer/render.js](viewer/render.js) | قلب الرسم: يشكّل كل كلمة بـ HarfBuzz ويرسمها SVG، كل glyph بلون حرفه؛ تستعمله الواجهة والحزمة معاً |
| [viewer/cards.css](viewer/cards.css) | شكل البطاقة وحده (الخط والإطار والصفوف وحجم الهاتف)؛ و`viewer.css` لشريط الواجهة |
| [viewer/nur-bayan-api.js](viewer/nur-bayan-api.js) | دوالّ الحزمة للمواقع: تحمّل ملفاتها من الموقع وترسم في Shadow DOM |
| [nur-bayan/](nur-bayan) | الحزمة التي ينسخها المبرمج إلى موقعه، يبنيها `scripts/build_package.py` فلا تُعدَّل يدوياً؛ وفيها `checksums.txt` ببصمات ملفاتها |
| [examples/](examples) | مثالان: صفحة كاملة (`page.html`)، وبطاقة برقمها وكلمة بألوانها (`card.html`) |
| [scripts/build_package.py](scripts/build_package.py) | يبني `nur-bayan/` من `viewer/` و`fonts/` و`pages/`، وخط الكتاب من `config.local.ini` |
| [viewer/vendor/](viewer/vendor) | harfbuzzjs 0.10.3 (`hb.js` و`hbjs.js` و`hb.wasm`) ورخصته |
| [scripts/build_viewer.py](scripts/build_viewer.py) | يكتب `viewer/data.js` من `pages/` و`fonts/fonts.json`، و`viewer/assets.js` وفيه `hb.wasm` وخطوط الرسم (base64): خط المصحف، وNoto Naskh، وخط الكتاب إن سُمّي ملفه في `config.local.ini` (`[paths] imlaei_font_file`، نحو `C:/Windows/Fonts/simpbdo.ttf`)، لأن المتصفح لا يجلب ملفاً من القرص؛ يُشغَّل بعد كل تصحيح |
| [fonts/](fonts) | خطوط الواجهة: الحرّة (OFL) ورخصها، وخط المجمع KFGQPC Uthmanic Hafs v3.0 للأمثلة القرآنية؛ و`fonts.json` يذكر لكل دور خطه وقيم الألوان والإطارات |
| [verdicts.csv](verdicts.csv) | حكم المراجع لكل بطاقة رُوجعت (`as_printed` أو `corrected`)، ومنه عمود `verified` في `review.csv` |

## طريقة الاستعمال

يكفي قراءة `pages/NNN.json` بأي لغة برمجة، أو فتح `exports/items.csv` في جدول بيانات. والنص يونيكود عادي؛ فلا يحتاج خطاً بعينه، والأشكال التي كانت تُصنع بالكاشيدة مسجَّلة خاصيةً في البطاقة.

### استعملها في موقعك

الحزمة `nur-bayan/` ترسم البطاقات كما في الواجهة تماماً: نفس الخطوط والألوان والرسم بـ HarfBuzz، ولا يحتاج المبرمج إلى بناء ولا إطار ولا خادم خاص.

1. انسخ مجلد `nur-bayan/` إلى موقعك (أو نزّل `nur-bayan-v1.0.zip` من صفحة الإصدارات)، أو حمّله مباشرة من jsDelivr: `https://cdn.jsdelivr.net/gh/kamalyaser31/nur-albayan-dataset@v1.0/nur-bayan/nur-bayan.js`.
2. أضف إلى صفحتك سطراً واحداً: `<script src="nur-bayan/nur-bayan.js"></script>`.
3. ارسم ما تريد:

```html
<div id="book"></div>
<script>NurBayan.page(34, document.getElementById("book"));</script>
```

والدوالّ كلها تُرجع Promise:

| الدالة | ما ترجعه |
| --- | --- |
| `NurBayan.page(n, into)` | عنصر يرسم صفحة الكتاب `n` (8 إلى 95) كاملة |
| `NurBayan.card(id, into)` | عنصر يرسم بطاقة واحدة برقمها، نحو `p043-r01-i1` |
| `NurBayan.word(text, colours, into, {script})` | عنصر يرسم كلمة بألوانها؛ `colours` على صيغة البيانات `[index, "base" أو "mark", لون]`، و`script: "uthmani"` لخط المصحف |
| `NurBayan.load(n)` | بيانات الصفحة `n` كما في `pages/`، ليرتّب المبرمج البطاقات بنفسه |
| `NurBayan.setup({ base })` | مكان الحزمة إن لم تكن بجانب ملف `nur-bayan.js` |

و`into` اختياري: يُضاف العنصر إليه إن أُعطي. والعنصر يرسم في Shadow DOM، فلا تمسّه أنماط الموقع ولا يمسّها؛ ويأخذ عرض ما يوضع فيه، ويعيد الرسم إذا تغيّر العرض، وعلى الهاتف تنزل البطاقات إلى سطر جديد بخط مقروء. ويُغيَّر حجم `word` بـ `font-size` على العنصر أو على ما حوله، وتظهر أرقام البطاقات بإضافة class `show-ids` إلى العنصر. والرسم مخفي عن قارئ الشاشة، ويقرأ مكانه نص البطاقة. والمثالان في `examples/`.

### واجهة العرض

افتح `viewer/index.html` في المتصفح، واختر الصفحة من القائمة أو بزرّي السابقة والتالية. وفيها خياران:

- **خط البطاقات:** خط الكتاب للبطاقات الإملائية وبطاقات الحروف (Simplified Arabic Bold، يُضمَّن عند البناء من `config.local.ini`)، أو الخط الحر Noto Naskh Arabic؛ وإن لم يُضمَّن خط الكتاب عُطّل خياره.
- **أرقام البطاقات:** تُظهر رقم كل بطاقة ليُذكر عند الإبلاغ عن خطأ.

وترسم الواجهة كل بطاقة كما طبعها الكتاب، وكل حرف وحركة بلونه: الأمثلة القرآنية بخط مصحف المدينة (KFGQPC Uthmanic Hafs v3.0)، والبقية بخط البطاقات. والرسم مخفي عن قارئ الشاشة، ويقرأ مكانه نص البطاقة نفسه، وهو الذي يُنسخ.

وبعد كل تصحيح بـ `scripts/edit_card.py` يُحدَّث الجدول وما تعرضه الواجهة:

```bash
python scripts/export_items.py && python scripts/build_viewer.py && python scripts/build_package.py
```

## المساهمة

التصحيح لا يكون إلا مقابل صورة الصفحة المطبوعة أو النسخة الورقية:

1. افتح قضية تذكر رقم البطاقة والصفحة والفرق.
2. لا يُقبل تصحيح يغيّر نصاً قرآنياً عن المطبوع؛ فإن كان في الكتاب خطأ مطبعي سُجّل في `errata.csv`.
3. سجل التغييرات العام في [CHANGELOG.md](CHANGELOG.md).

## English

The text of the Arabic primer «Nur al-Bayan» (5th edition) as plain Unicode data that matches the printed book. Version 1.0: card IDs are fixed from here on, and a few places still await a check against the paper copy. The viewer is at https://kamalyaser31.github.io/nur-albayan-dataset/viewer/. To show the cards on your own site with the same fonts and colours, copy `nur-bayan/` (or load it from jsDelivr), add `<script src="nur-bayan/nur-bayan.js"></script>`, and call `NurBayan.page(34, element)`, `NurBayan.card("p043-r01-i1", element)` or `NurBayan.word(text, colours, element)`; it draws inside a Shadow DOM, so your CSS and the cards never clash. Every card has a permanent ID, the Quranic text is never altered, and differences from the Mushaf are recorded, not silently fixed. See [plan.md](plan.md) and [normalization.md](normalization.md).

## بيانات المطور (Developer Details)

- **المطور:** كمال ياسر (Kamal Yaser)
- **البريد الإلكتروني:** [kamalyaser31@gmail.com](mailto:kamalyaser31@gmail.com)
- **تيليجرام:** [@kamalyaser31](https://t.me/kamalyaser31)

---

## رخصة الاستخدام (License)

نص الكتاب ملك لناشره، ومنشور برخصة CC BY-NC-ND 4.0 مؤقتاً حتى يكتب الناشر شروطه، مع شرط ألّا يُغيَّر النص القرآني. والخطوط الحرّة في `fonts/` برخصة SIL Open Font License 1.1، ورخصة كل خط بجانبه؛ وخط المجمع بشروط مجمع الملك فهد لطباعة المصحف الشريف، وharfbuzzjs برخصة MIT.
