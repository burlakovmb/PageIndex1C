<#
.SYNOPSIS
    Подготовка стенда и прогон проверок ядра PDF на реальном корпусе.

.DESCRIPTION
    YAXUnit выполняет тесты в безопасном режиме расширения, где запрещены
    файловые операции. Флаг «Безопасный режим» хранится в регистрации
    расширения в самой информационной базе, а команда его снятия
    (`ibcmd infobase config extension update --name=... --safe-mode=no`)
    принимает только латинские имена расширений. Имя расширения тестов по
    правилу проекта русское, поэтому стенд собирает из выгрузки расширения
    второе, стендовое расширение с латинским именем PDFCoreTests и
    отключённым безопасным режимом, и прогоняет тесты в нём.

    Стендовое расширение - локальный артефакт каталога build/ (в git не
    попадает): имена объектов в нём заменены на латинские, идентификаторы
    метаданных перегенерированы, чтобы платформа не считала его дублем
    русского расширения.

    Стендовая ИБ создаётся один раз: библиотека как основная конфигурация,
    расширения YAXUNIT и ТестыИндексацииСтраницДокументов (docs/golden/stand.md).

.PARAMETER ИБ
    Каталог файловой стендовой информационной базы.

.PARAMETER Корень
    Корень репозитория PageIndex1C.

.PARAMETER ОжиданиеСекунд
    Предельное время одной внешней команды.

.EXAMPLE
    powershell -ExecutionPolicy Bypass -File подготовка_стенда.ps1
#>

[CmdletBinding()]
param(
    [string] $ИБ = 'E:\git\PageIndex1C\build\ib-стенд',
    [string] $Корень = 'E:\git\PageIndex1C',
    [int] $ОжиданиеСекунд = 1800
)

$ErrorActionPreference = 'Stop'

$ЛатинскоеИмя = 'PDFCoreTests'
$РусскоеИмя = 'ТестыИндексацииСтраницДокументов'
$СлужебныйМодуль = 'utИндексацияСтраницДокументовTest'
$СлужебныйМодульЛатинский = 'utPDFCoreTestsTest'
$Библиотека = 'ИндексацияСтраницДокументов'

$Компоненты = 'C:\Program Files\1C\1CE\components\1c-edt-2026.1.2+2-x86_64'
$КлиентЭДТ = Join-Path $Компоненты '1cedtcli.exe'
$Бин = 'C:\Program Files\1cv8\8.3.27.2214\bin'
$Ибcmd = Join-Path $Бин 'ibcmd.exe'
$Клиент = Join-Path $Бин '1cv8c.exe'

$Временный = Join-Path $env:TEMP ("стенд-pdf-" + (Get-Date -Format 'yyyyMMdd-HHmmss'))
$РабочаяОбласть = Join-Path $Временный ("workspace-" + (Get-Date -Format 'yyyyMMdd-HHmmss'))
$XmlБиблиотеки = Join-Path $Временный 'xml-библиотека'
$XmlРасширения = Join-Path $Временный 'xml-расширение'
$XmlСтенда = Join-Path $Корень 'build\стенд\xml'
$XmlДвижка = Join-Path $Корень 'build\стенд\yaxunit-xml'
$Настройки = Join-Path $Временный 'yaxunit.json'
$Отчёт = Join-Path $Временный 'yaxunit-report.xml'
$Замер = Join-Path $env:TEMP 'pdf-производительность-этап02.txt'
$ЖурналЭДТ = Join-Path $Временный 'edt.log'

function Написать([string] $Текст) {
    Write-Host "[стенд] $Текст"
}

# Запускает внешнюю команду с предельным временем ожидания.
#
# Параметры:
#   Файл - исполняемый файл;
#   Аргументы - массив аргументов;
#   Журнал - файл, куда пишется стандартный вывод и ошибки.
#
# Возвращает код возврата; по истечении времени ожидания процесс снимается.
function ЗапуститьОжидание([string] $Файл, [string[]] $Аргументы, [string] $Журнал) {
    $Параметры = @{
        FilePath = $Файл
        ArgumentList = $Аргументы
        PassThru = $true
        NoNewWindow = $true
    }
    if ($Журнал) {
        $Параметры.RedirectStandardOutput = "$Журнал.out"
        $Параметры.RedirectStandardError = "$Журнал.err"
    }
    $Процесс = Start-Process @Параметры
    $Процесс | Wait-Process -Timeout $ОжиданиеСекунд -ErrorAction SilentlyContinue
    if (-not $Процесс.HasExited) {
        $Процесс | Stop-Process -Force
        Написать "превышено время ожидания: $(Split-Path $Файл -Leaf) $($Аргументы -join ' ')"
        return -1
    }
    return $Процесс.ExitCode
}

# Выгружает библиотеку и расширение тестов в XML через 1C:EDT.
function ВыгрузитьПроекты {
    foreach ($Каталог in @($РабочаяОбласть, $XmlБиблиотеки, $XmlРасширения)) {
        if (Test-Path $Каталог) { Remove-Item $Каталог -Recurse -Force }
    }
    if (Test-Path $ЖурналЭДТ) { Remove-Item $ЖурналЭДТ -Force }

    for ($Попытка = 1; $Попытка -le 2; $Попытка++) {
        $Код = ЗапуститьОжидание $КлиентЭДТ @('-data', $РабочаяОбласть, '-command', 'import',
            '--project', (Join-Path $Корень $Библиотека)) $ЖурналЭДТ
        if ($Код -eq 0) {
            $Код = ЗапуститьОжидание $КлиентЭДТ @('-data', $РабочаяОбласть, '-command', 'import',
                '--project', (Join-Path $Корень $РусскоеИмя)) $ЖурналЭДТ
        }
        if ($Код -eq 0) {
            $Код = ЗапуститьОжидание $КлиентЭДТ @('-data', $РабочаяОбласть, '-command', 'export',
                '--project-name', $Библиотека, '--configuration-files', $XmlБиблиотеки) $ЖурналЭДТ
        }
        if ($Код -eq 0) {
            $Код = ЗапуститьОжидание $КлиентЭДТ @('-data', $РабочаяОбласть, '-command', 'export',
                '--project-name', $РусскоеИмя, '--configuration-files', $XmlРасширения) $ЖурналЭДТ
        }

        $ЕстьБиблиотека = Test-Path (Join-Path $XmlБиблиотеки 'Configuration.xml')
        $ЕстьРасширение = Test-Path (Join-Path $XmlРасширения 'Configuration.xml')
        if ($ЕстьБиблиотека -and $ЕстьРасширение) { break }
        Написать "выгрузка не удалась, попытка $Попытка"
    }

    if (-not $ЕстьБиблиотека -or -not $ЕстьРасширение) {
        if (Test-Path $ЖурналЭДТ) {
            Get-Content $ЖурналЭДТ -Tail 25 | ForEach-Object { Write-Host "    $_" }
        }
        throw 'не удалось выгрузить проекты в XML'
    }
    Написать 'XML библиотеки и расширения тестов выгружены'
}

# Собирает стендовое расширение из выгрузки русского: латинские имена
# объектов и новые идентификаторы метаданных.
function СобратьСтендовоеРасширение {
    if (Test-Path $XmlСтенда) { Remove-Item $XmlСтенда -Recurse -Force }
    New-Item -ItemType Directory -Path (Split-Path $XmlСтенда) -Force | Out-Null
    Copy-Item $XmlРасширения $XmlСтенда -Recurse -Force

    # Сведения о выгрузке привязаны к исходным идентификаторам - не нужны.
    Get-ChildItem $XmlСтенда -Recurse -File -Filter 'ConfigDumpInfo.xml' | Remove-Item -Force

    $Замены = @(
        @{ Было = $РусскоеИмя; Стало = $ЛатинскоеИмя },
        @{ Было = $СлужебныйМодуль; Стало = $СлужебныйМодульЛатинский }
    )

    $Элементы = Get-ChildItem $XmlСтенда -Recurse -Force | Sort-Object { $_.FullName.Length } -Descending
    foreach ($Элемент in $Элементы) {
        foreach ($Замена in $Замены) {
            if ($Элемент.Name.Contains($Замена.Было)) {
                Rename-Item -LiteralPath $Элемент.FullName -NewName $Элемент.Name.Replace($Замена.Было, $Замена.Стало) -Force
                break
            }
        }
    }

    $ШаблонИдентификатора = [regex] '(uuid|objectId)="[0-9a-fA-F-]{36}"'
    $Файлы = Get-ChildItem $XmlСтенда -Recurse -File
    foreach ($Файл in $Файлы) {
        $Текст = [System.IO.File]::ReadAllText($Файл.FullName, [System.Text.Encoding]::UTF8)
        $Исходный = $Текст
        foreach ($Замена in $Замены) {
            $Текст = $Текст.Replace($Замена.Было, $Замена.Стало)
        }
        $Текст = $ШаблонИдентификатора.Replace($Текст, {
            param($Совпадение)
            "$($Совпадение.Groups[1].Value)=`"$([guid]::NewGuid())`""
        })
        if ($Текст -ne $Исходный) {
            [System.IO.File]::WriteAllText($Файл.FullName, $Текст, (New-Object System.Text.UTF8Encoding($true)))
        }
    }
    Написать "стендовое расширение собрано: $XmlСтенда"
}

# Обновляет основную конфигурацию стендовой ИБ свежей выгрузкой библиотеки.
function ОбновитьБиблиотеку {
    $Код = ЗапуститьОжидание $Ибcmd @('infobase', 'config', 'import', "--db-path=$ИБ", $XmlБиблиотеки) $null
    if ($Код -ne 0) { throw 'ошибка импорта библиотеки в стендовую ИБ' }

    $Код = ЗапуститьОжидание $Ибcmd @('infobase', 'config', 'apply', "--db-path=$ИБ", '--force') $null
    if ($Код -ne 0) { throw 'ошибка применения библиотеки в стендовой ИБ' }

    Написать 'библиотека в стендовой ИБ обновлена'
}

# Создаёт стендовую информационную базу: библиотека как основная
# конфигурация, расширение движка YAXUnit, безопасный режим движка снят.
#
# Расширение тестов в базе не создаётся намеренно: два расширения одного
# назначения с общим префиксом имён платформа подключает к сеансу только
# частично, и YAXUnit перестаёт видеть сценарии. Поэтому стенд работает с
# одним расширением тестов - стендовым.
function СоздатьСтендовуюИБ {
    if (Test-Path $ИБ) { Remove-Item $ИБ -Recurse -Force }
    if (-not (Test-Path (Join-Path $XmlДвижка 'Configuration.xml'))) {
        throw "нет выгрузки движка YAXUnit: $XmlДвижка. Снимите её с базы, где движок уже установлен: ibcmd infobase config export --db-path=<база> --extension=YAXUNIT <каталог>"
    }

    $Код = ЗапуститьОжидание $Ибcmd @('infobase', 'create', "--db-path=$ИБ") $null
    if ($Код -ne 0) { throw 'не удалось создать стендовую ИБ' }

    $Код = ЗапуститьОжидание $Ибcmd @('infobase', 'config', 'import', "--db-path=$ИБ", $XmlБиблиотеки) $null
    if ($Код -ne 0) { throw 'ошибка импорта библиотеки в стендовую ИБ' }

    $Код = ЗапуститьОжидание $Ибcmd @('infobase', 'config', 'apply', "--db-path=$ИБ", '--force') $null
    if ($Код -ne 0) { throw 'ошибка применения библиотеки в стендовой ИБ' }

    $Код = ЗапуститьОжидание $Ибcmd @('infobase', 'config', 'import', "--db-path=$ИБ",
        '--extension=YAXUNIT', $XmlДвижка) $null
    if ($Код -ne 0) { throw 'ошибка импорта движка YAXUnit' }

    $Код = ЗапуститьОжидание $Ибcmd @('infobase', 'config', 'extension', 'update', "--db-path=$ИБ",
        '--name=YAXUNIT', '--safe-mode=no', '--unsafe-action-protection=no') $null
    if ($Код -ne 0) { throw 'ошибка отключения безопасного режима движка' }

    $Код = ЗапуститьОжидание $Ибcmd @('infobase', 'config', 'apply', "--db-path=$ИБ",
        '--extension=YAXUNIT', '--force') $null
    if ($Код -ne 0) { throw 'ошибка применения движка' }

    Написать "стендовая ИБ создана: $ИБ"
}

# Устанавливает стендовое расширение и снимает с него безопасный режим.
function УстановитьСтендовоеРасширение {
    $Код = ЗапуститьОжидание $Ибcmd @('infobase', 'config', 'import', "--db-path=$ИБ",
        "--extension=$ЛатинскоеИмя", $XmlСтенда) $null
    if ($Код -ne 0) { throw 'ошибка импорта стендового расширения' }

    $Код = ЗапуститьОжидание $Ибcmd @('infobase', 'config', 'extension', 'update', "--db-path=$ИБ",
        "--name=$ЛатинскоеИмя", '--safe-mode=no', '--unsafe-action-protection=no') $null
    if ($Код -ne 0) { throw 'ошибка отключения безопасного режима стендового расширения' }

    $Код = ЗапуститьОжидание $Ибcmd @('infobase', 'config', 'apply', "--db-path=$ИБ",
        "--extension=$ЛатинскоеИмя", '--force') $null
    if ($Код -ne 0) { throw 'ошибка применения стендового расширения' }

    $Список = & $Ибcmd infobase config extension list --db-path=$ИБ 2>&1
    $Строки = $Список | Select-String -Pattern '^name|^safe-mode' | ForEach-Object { $_.Line.Trim() }
    Написать "расширения в базе: $($Строки -join '; ')"
}

# Прогоняет тесты стендового расширения через YAXUnit.
function ЗапуститьТесты {
    $НастройкиJson = @"
{
  "reportFormat": "jUnit",
  "reportPath": "$($Отчёт -replace '\\', '\\')",
  "closeAfterTests": true,
  "filter": { "extensions": ["$ЛатинскоеИмя"] }
}
"@
    [System.IO.File]::WriteAllText($Настройки, $НастройкиJson, (New-Object System.Text.UTF8Encoding($false)))
    if (Test-Path $Отчёт) { Remove-Item $Отчёт -Force }
    if (Test-Path $Замер) { Remove-Item $Замер -Force }
    Get-Process -Name '1cv8*' -ErrorAction SilentlyContinue | Stop-Process -Force

    $Код = ЗапуститьОжидание $Клиент @('ENTERPRISE', "/F$ИБ", "/C""RunUnitTests=$Настройки""",
        '/DisableStartupDialogs', '/DisableStartupMessages') $null
    if ($Код -ne 0) { Написать "клиент завершился с кодом $Код" }
}

# Печатает сводку прогона и валит стенд при падениях.
function ПоказатьРезультаты {
    if (-not (Test-Path $Отчёт)) { throw 'отчёт YAXUnit не сформирован' }

    [xml] $Документ = Get-Content $Отчёт -Raw -Encoding UTF8
    $Наборы = $Документ.testsuites.testsuite
    $ВсегоТестов = ($Наборы | ForEach-Object { [int] $_.tests } | Measure-Object -Sum).Sum
    $ВсегоОшибок = ($Наборы | ForEach-Object { [int] $_.errors } | Measure-Object -Sum).Sum
    $ВсегоОтказов = ($Наборы | ForEach-Object { [int] $_.failures } | Measure-Object -Sum).Sum

    Написать "тестов: $ВсегоТестов, ошибок: $ВсегоОшибок, отказов: $ВсегоОтказов"
    $Наборы.testcase | Where-Object { $_.failure -or $_.error } | ForEach-Object {
        $Текст = if ($_.error) { $_.error.'#text' } else { $_.failure.'#text' }
        $ПерваяСтрока = ($Текст -split "`n" | Select-Object -First 1)
        Написать "ПРОБЛЕМА $($_.name): $ПерваяСтрока"
    }

    if (Test-Path $Замер) {
        Написать 'замер производительности:'
        Get-Content $Замер -Encoding UTF8 | ForEach-Object { Write-Host "    $_" }
    }

    if ($ВсегоОшибок -ne 0 -or $ВсегоОтказов -ne 0) { throw 'есть падающие тесты' }
}

Написать "стендовая ИБ: $ИБ"
New-Item -ItemType Directory -Path $Временный -Force | Out-Null

ВыгрузитьПроекты
if (Test-Path (Join-Path $ИБ '1Cv8.1CD')) {
    ОбновитьБиблиотеку
} Else {
    СоздатьСтендовуюИБ
}
СобратьСтендовоеРасширение
УстановитьСтендовоеРасширение
ЗапуститьТесты
ПоказатьРезультаты
Написать 'готово'
