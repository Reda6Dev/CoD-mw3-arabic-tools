# تعريب Call of Duty: Modern Warfare 3 (2011) | Arabic Localization for Call of Duty: Modern Warfare 3 (2011)

<!--SCREENS-->

## لقطات | Screenshots

<p align="center"><img src="screenshots/shot_01.png" width="720"><br><em>القائمة الرئيسية</em></p>

<p align="center"><img src="screenshots/shot_02.png" width="720"><br><em>شاشة الخيارات</em></p>

<p align="center"><img src="screenshots/shot_03.png" width="720"><br><em>حوار في مهمة</em></p>

<!--/SCREENS-->


## بالعربية

أداة وترجمة عربية لنصوص طور القصة (القوائم، الحوار، الترجمة أسفل الشاشة، الواجهة) في **Call of Duty: Modern Warfare 3 (2011)** على الحاسوب. تعمل الأداة بتعديل نسختك المثبتة في مكانها، وتغيّر الخط ليدعم العربية بحروفها المتصلة.

### ما الذي في هذا المستودع
- الأداة (بايثون) وإعدادات الخط.
- الترجمة العربية فقط (مجلد `work/arabic`).
- **لا توجد أي ملفات من اللعبة هنا.** الأداة تأخذ ما تحتاجه من نسختك أنت.

### طريقة الاستخدام (الأسهل)
1. من صفحة **Releases** حمّل `MW3_Arabic.exe`.
2. شغّله، واختر مجلد اللعبة (المجلد الذي فيه `zone` و`main`). يحاول البرنامج إيجاده تلقائيا.
3. اضغط «تركيب العربي» وانتظر قرابة 3 دقائق ولا تغلق النافذة.
4. شغّل اللعبة. لإرجاع الأصلي اضغط «إرجاع الأصلي».

### الطريقة اليدوية
تحتاج Python 3 مع `pillow` و`numpy`. ضع مسار اللعبة في `game_path.txt` (سطر واحد دون علامات اقتباس)، ثم شغّل ملفات bat بالترتيب: استخراج، بناء، تركيب. وللاسترجاع شغّل ملف الاسترجاع.

### تنبيهات
- تُنسخ الملفات الأصلية احتياطيا بامتداد `.bak` قبل التعديل. يستحسن مع ذلك نسخ مجلد اللعبة.
- للنسخة الأصلية من اللعبة، ولطور القصة فقط. لا تستخدمها مع اللعب أونلاين أو أي نظام حماية.
- مشروع هواة غير رسمي، ولا علاقة له بشركة Activision أو بأي جهة تملك اللعبة. اسم اللعبة وعلاماتها لأصحابها.
- الترجمة جهد شخصي وقد تحتوي أخطاء. المقترحات في Issues مرحب بها.
- قد تنبّه بعض مضادات الفيروسات على الملف التنفيذي خطأً (مبني بـ PyInstaller). الكود مفتوح هنا للتحقق، ويمكنك استعمال الطريقة اليدوية.

### الرخصة
الكود بترخيص MIT. خطوط DejaVu لها رخصتها (`LICENSE_DejaVu.txt`).

---

## English

A tool and Arabic translation for the single-player text (menus, dialogue, subtitles, UI) of **Call of Duty: Modern Warfare 3 (2011)** on PC. It patches your installed copy in place and swaps the font so Arabic renders with correctly joined letters.

**This repository contains no game files.** The tool reads what it needs from your own installation.

### Quick start
1. Download `MW3_Arabic.exe` from **Releases**.
2. Run it and pick your game folder (the one containing `zone` and `main`).
3. Click the install button and wait about 3 minutes. Do not close the window.
4. Start the game. Use the restore button to go back to the original.

### Manual
Requires Python 3 with `pillow` and `numpy`. Put your game path in `game_path.txt`, then run the bat files in order: extract, build, install. Use the restore bat to undo.

### Notes
- Original files are backed up as `.bak` before patching; back up your game folder anyway.
- For a legitimate copy of the game, single-player only. Do not use with online play or anti-cheat.
- Unofficial fan project, not affiliated with Activision. Game names and marks belong to their owners.
- Some antivirus tools may flag the PyInstaller-built EXE; the source is here for review.

### License
Code: MIT. DejaVu fonts keep their own license (`LICENSE_DejaVu.txt`).
