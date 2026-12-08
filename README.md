# داتا سيت نور البيان

نصُّ كتاب «نور البيان لتعليم القراءة وترتيل القرآن» (الطبعة الخامسة، جمع طارق السعيد) بيانات مفتوحة البنية، مطابقةً للمطبوع حرفاً وضبطاً ولوناً، يقرؤها أي برنامج وأي خط، بلا صور ولا ملفات خطوط.

> **الحالة:** قيد البناء، مستودع خاص حتى الإصدار 1.0. حُوّلت صفحات الكتاب 8-95 وقوبلت بالشاهدين، ولم تُراجع على الصور بعد؛ والخطة كاملة في [plan.md](plan.md).

## الغاية

- نص واحد موثوق للكتاب تبني عليه التطبيقات والألعاب والأبحاث، دون أن ينقل كل مشروع النص من جديد.
- كل بطاقة (كلمة أو مثال أو مقطع) لها رقم ثابت لا يتغير بعد 1.0، فيشير إليها أي مشروع بعينها.
- الكتاب هو المرجع: الفحص الآلي يكشف الفرق عن المصحف ولا يغيّر كلمة، وكل تعديل مسجَّل بقيمته القديمة.

## المحتوى

| الملف | ما فيه |
| --- | --- |
| [plan.md](plan.md) | خطة البناء وقراراتها |
| [normalization.md](normalization.md) | الرموز المسموحة، ومعاملة الكاشيدة، وقاعدة التوحيد عند المقارنة |
| [status.csv](status.csv) | حالة كل صفحة من الـ95: التحويل، والمراجعة على الصورة، وعلى المصحف، ومن شيخ |
| [errata.csv](errata.csv) | أخطاء الكتاب المطبعية؛ تُسجَّل هنا ويبقى النص كما طُبع |
| [pages/](pages) | صفحة لكل ملف (`008.json` إلى `095.json`): رأس الصفحة، وأقسامها، وبطاقاتها برقمها الثابت ونصها ورسمها ونوعها (A مثال قرآني، B1 كلمة قرآنية، C حروف ومقاطع، D إملائي ونثر) وألوانها حرفاً حرفاً |
| [exports/items.csv](exports/items.csv) | كل البطاقات في جدول واحد لغير المبرمجين، والألوان فيه مختصرة (من-إلى:نوع:لون) |
| `book.json` | بيانات الكتاب (تأتي قبل 1.0) |
| [quran-refs.csv](quran-refs.csv) | مواضع النوعين A وB1 في المصحف: مستوى المطابقة (`exact` أو `normalized` أو `waqf` أو `marks` أو `spelling` أو `none`)، وعدد المواضع، والمراجع (سورة:آية)، ونص المصحف، والفرق بأكواده، وعمود `decision` لقرار المراجع |
| [review.csv](review.csv) | حالة كل بطاقة بالشاهدين: `agree`، أو `differ_html`، أو `not_in_mushaf`، أو `mushaf_spelling` أو `mushaf_marks` أو `mushaf_waqf`، أو `no_witness`؛ وعمود `verified` لما راجعه إنسان. وهي قائمة عمل المراجعة |
| [scripts/convert.py](scripts/convert.py) | يحوّل `seed/book` من مستودع nur-albayan إلى `pages/` و`exports/`: `python scripts/convert.py --src <nur-albayan>/seed/book` (أو `[paths] seed_book` في `config.local.ini`)، و`--dry-run` للفحص بلا كتابة |
| [run_tests.py](run_tests.py) | فحوص المحوّل: عدد البطاقات، وثبات الأرقام، وقاعدة الكاشيدة، والأشكال، والألوان |
| [scripts/compare.py](scripts/compare.py) | يكتب `review.csv` و`quran-refs.csv` من الشاهدين دون تغيير نص: `python scripts/compare.py` (المسارات في `config.local.ini` أو `--html` و`--mushaf`)، و`--pages 43-46` لصفحات بعينها |
| [scripts/compare_html.py](scripts/compare_html.py) | يقارن بطاقات `seed/book` بصفحات `nur-albayan-pages` ويعرض الفروق دون أن يكتب شيئاً |
| [changes.csv](changes.csv) | كل تصحيح بعد المراجعة: رقم البطاقة، والقديم، والجديد، والسبب، والمراجع، والتاريخ؛ يطبّقه المحوّل ولا يُمسّ `seed/book`. والجديد بطول القديم، أو أقصر منه بحذف حروف فقط، فتبقى الألوان على حروفها |
| [section-options.csv](section-options.csv) | خيارات أقسام أغفلها `seed/book` وثبتت من صور الكتاب (كالحركات الحمراء `marks=red`، أو حركات الحروف السوداء وحدها `inkmarks=red`، أو لون الحروف غير الملوّنة `ink=blue`، أو تبديل لون الحروف الملوّنة `retint=purple:blue`، أو تبديل لون نهائي في القسم أو عمود منه `recolour=green:red@1`، أو لون عمود `inkcol=3:purple` أو بطاقات بعينها `inkitem=5,6:purple`، والقيمة `-` تحذف خياراً): الصفحة، ورقم القسم، والخيار، والقيمة، والسبب؛ يطبّقها المحوّل |
| [colour-changes.csv](colour-changes.csv) | تصحيح لون حرف أو حركة في بطاقة بعينها بعد المراجعة: رقم البطاقة، وموضع المحرف، والقديم، والجديد، والسبب |
| [scripts/patterns.py](scripts/patterns.py) | نمط ألوان كل قسم في سطر (ألوان الحروف، ولون حركات الحروف السوداء)، لمقابلته بصورة الصفحة |
| [viewer/index.html](viewer/index.html) | واجهة العرض: بطاقات كل صفحة كما طُبعت، بخطها وألوانها وإطاراتها، تُفتح من القرص مباشرة، ومعها خيار إظهار أرقام البطاقات للمراجعة |
| [viewer/render.js](viewer/render.js) | مكتبة العرض للمطورين، بلا إطار ولا بناء: `NurBayan.renderCard(card, section, style)` و`NurBayan.renderPage(page, style)` |
| [scripts/build_viewer.py](scripts/build_viewer.py) | يكتب `viewer/data.js` من `pages/` و`fonts/fonts.json`؛ يُشغَّل بعد كل تحويل |
| [fonts/](fonts) | الخطوط الحرّة (OFL) ورخصها، و`fonts.json` الذي يذكر لكل دور خط الكتاب وبديله الحر وقيم الألوان والإطارات |
| [verdicts.csv](verdicts.csv) | حكم المراجع لكل بطاقة رُوجعت (`as_printed` أو `corrected`)، ومنه عمود `verified` في `review.csv` |
| `checksums.txt` | بصمات ملفات الإصدار (قبل 1.0) |

## طريقة الاستعمال

حين تُنشر الصفحات يكفي قراءة `pages/NNN.json` بأي لغة برمجة، أو فتح `exports/items.csv` في جدول بيانات. والنص يونيكود عادي؛ فلا يحتاج خطاً بعينه، والأشكال التي كانت تُصنع بالكاشيدة مسجَّلة خاصيةً في البطاقة.

### واجهة العرض

افتح `viewer/index.html` في المتصفح، واختر الصفحة من القائمة أو بزرّي السابقة والتالية. وفيها ثلاثة خيارات:

- **خط البطاقات:** خط الكتاب (Simplified Arabic Bold، وهو على كل Windows)، أو الخط الحر Noto Naskh Arabic لمن لا يملكه.
- **النص القرآني:** كما في الكتاب، أو بخط عثماني (Amiri Quran أو Scheherazade New) لمن أراد شكل المصحف. والكتاب نفسه لا يستعمل خطاً عثمانياً.
- **أرقام البطاقات:** تُظهر رقم كل بطاقة ليُذكر عند الإبلاغ عن خطأ.

وبعد كل تحويل يُحدَّث ما تعرضه الواجهة:

```bash
python scripts/build_viewer.py
```

## المساهمة

التصحيح لا يكون إلا مقابل صورة الصفحة المطبوعة أو النسخة الورقية:

1. افتح قضية تذكر رقم البطاقة والصفحة والفرق.
2. لا يُقبل تصحيح يغيّر نصاً قرآنياً عن المطبوع؛ فإن كان في الكتاب خطأ مطبعي سُجّل في `errata.csv`.
3. سجل التغييرات العام في [CHANGELOG.md](CHANGELOG.md).

## English

The text of the Arabic primer «Nur al-Bayan» (5th edition) as plain Unicode data that matches the printed book. Work in progress: private until 1.0. Every card gets a permanent ID, the Quranic text is never altered, and differences from the Mushaf are recorded, not silently fixed. See [plan.md](plan.md) and [normalization.md](normalization.md).

## بيانات المطور (Developer Details)

- **المطور:** كمال ياسر (Kamal Yaser)
- **البريد الإلكتروني:** [kamalyaser31@gmail.com](mailto:kamalyaser31@gmail.com)
- **تيليجرام:** [@kamalyaser31](https://t.me/kamalyaser31)

---

## رخصة الاستخدام (License)

نص الكتاب ملك لناشره، ومنشور برخصة CC BY-NC-ND 4.0 مؤقتاً حتى يكتب الناشر شروطه، مع شرط ألّا يُغيَّر النص القرآني. والخطوط في `fonts/` برخصة SIL Open Font License 1.1، ورخصة كل خط بجانبه.
