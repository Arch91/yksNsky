<h1 align="center">yks'N'sky</h1>

Два байтсваппера сигнатур **Skyrim**

**ykstosky** — из BE в LE  
**skytoyks** — из LE в BE

Делались путём сравнения файлов _SKYRIM.ESM_ от PS3 и _Skyrim.esm_ от ПК Skyrim LE aka Oldrim. Могут содержать ошибки в каких-то сигнатурах, так что читайте комментарии исходников для той или иной сигнатуры, где я был уверен при сравнении, а где нет. Первоначально предназначались для сваппинга только самого файла _SKYRIM.ESM_, но может быть использовано и для других мастер-файлов и плагинов. Всё же, об ошибках вы предупреждены, а также учтите, что плагин/мастер-файл должен быть такой, который использует файлы локализации _.STRINGS .ILSTRINGS .DLSTRINGS_ (иначе получится так, что те сигнатуры включают в себя strings имён и текстов, и алгоритм свапа для них уже нужен будет другой...)

Используйте код как вам захочется, меня можете не спрашивать. Но, всё же, буду признателен, если при использовании вы, найдя ошибки в логике применения сваппинга для той или иной сигнатуры, уведомите меня об этом :D

Также, в папке _additional tools_ есть исходники распаковщика/запаковщика fuz диалоговых файлов, DDS⇔DDX конвертации текстур, а также без исходников в релизах 'hkxtoxkh' конвертер hkxcmd файлов анимации hkx с доп.прогой правки 19го (если считать с первого, или это 0x12ый) байта, что оперируется bat-скриптом. Для конвертации текстур могут потребоваться доп.утилиты, что можно найти в [репозитории DeathDealer33](https://github.com/DeathDealer33/Skyrim-DDX-Tool), на исходнике которого находящиеся здесь тузлы касательно конвертации текстур и базированы.
<br><br><br>
ENG:  
Two signature byte-swappers for **Skyrim**

**ykstosky** — from BE to LE  
**skytoyks** — from LE to BE

These tools were created by comparing the _SKYRIM.ESM_ file from the PS3 version with the _Skyrim.esm_ file from the PC version of Skyrim LE aka Oldrim. The tools may contain inaccuracies/mistakes in certain signatures, so please read the comments in the source code for each specific signature (sorry, English-understanding guys, due to my defective English, it is quite complicated for me to translate their meaning precisely correct) to see where the mapping is guaranteed and where I had doubts. Originally designed exclusively for swapping the main _SKYRIM.ESM_ file, they can also be used for other master files and plugins. However also, while you are warned about potential issues, please note that the target plugin or master file must be of that kind which uses external localization files _.STRINGS .ILSTRINGS .DLSTRINGS_ (otherwise, the text strings and names will remain embedded inside those signatures, which would require a different appropriate swapping algorithm...)

Feel free to use, modify, and distribute this code however you like — no need to ask the permission from me. Even so, if you use these tools and find any logical errors in how specific signatures are swapped, I would highly appreciate it if you could notify me about them :D

Also, the _additional tools_ folder contains the source code for the fuz dialogue files extractor/packer, DDS⇔DDX texture conversion, and also in the Releases section, without source code, there is 'hkxtoxkh' — an hkxcmd converter for hkx animation files with a subtool for setting the 19th byte (1-based, or offset 0x12), operated by a bat-script. Texture conversion may require additional utilities, which can be found in [DeathDealer33's repository](https://github.com/DeathDealer33/Skyrim-DDX-Tool), the source that specifically the texture conversion tools here are based on.
