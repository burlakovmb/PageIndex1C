# Быстрый прогон тестов YAXUnit через MCP-сервер EDT.
#
# Зачем: стенд отвечает за полный регресс, но полный прогон занимает около часа.
# Для итераций по измененному коду нужен прогон за минуту: этот скрипт сам
# снимает зависшие клиенты, освобождает сессии базы, при необходимости обновляет
# базу и запускает только указанные тесты.
#
# Требует: EDT запущен, MCP-сервер EDT на 127.0.0.1:8765, настройка запуска
# ТестыYAXUnit, тесты в базе установлены.
#
# Примеры:
#   .\быстрые-тесты.ps1 -Тесты 'ТестыИндексацииСтраницДокументов.СаммариЛистьевИРазделов'
#   .\быстрые-тесты.ps1 -Тесты $список -Обновить
#
param(
	[string[]] $Тесты = @(),
	[string[]] $Модули = @(),
	[string] $ФайлТестов = '',
	[switch] $Обновить,
	[int] $ТаймаутСекунд = 600
)

$ErrorActionPreference = 'Stop'
$Адрес = 'http://127.0.0.1:8765/mcp'
$Проект = 'ИндексацияСтраницДокументов'
$Приложение = 'ServerApplication.PageIndex'
$ПроектТестов = 'ТестыИндексацииСтраницДокументов'
$Настройка = 'ТестыYAXUnit'
$КаталогОтчетов = Join-Path $env:TEMP 'edt-mcp-yaxunit'
$КореньРепозитория = Split-Path -Parent (Split-Path -Parent $PSScriptRoot)

function Написать([string] $Текст) { Write-Host "[тесты] $Текст" }

# 1. Снимаем клиентов прошлых прогонов: иначе они держат базу и мешают обновлению.
$Клиенты = Get-CimInstance Win32_Process -Filter "Name='1cv8c.exe'" |
	Where-Object { $_.CommandLine -like '*edt-mcp-yaxunit*' }
foreach ($Клиент in $Клиенты) {
	Stop-Process -Id $Клиент.ProcessId -Force -ErrorAction SilentlyContinue
	Написать "снят зависший клиент $($Клиент.ProcessId)"
}

# 1.1. Мок-сервер LLM: тесты обращаются к 127.0.0.1:8099, поднимаем его сами.
$МокКаталог = Join-Path $КореньРепозитория 'tools\mock-llm'
$МокЖурнал = Join-Path $env:TEMP 'edt-tests-мок.log'
$МокПроцесс = $null
function ПроверитьМок {
	try { Invoke-RestMethod -Uri 'http://127.0.0.1:8099/health' -TimeoutSec 1 | Out-Null; return $true } catch { return $false }
}
if (-not (ПроверитьМок)) {
	$Питон = 'C:\Users\burla\AppData\Local\Programs\Python\Python312\python.exe'
	if ((Test-Path $Питон) -and (Test-Path (Join-Path $МокКаталог 'сервер.py'))) {
		$Аргументы = @('сервер.py', '--порт', '8099', '--сценарий', 'сценарии/успех.json',
			'--журнал', $МокЖурнал)
		$МокПроцесс = Start-Process -FilePath $Питон -ArgumentList $Аргументы -WorkingDirectory $МокКаталог `
			-PassThru -WindowStyle Hidden
		$Край = (Get-Date).AddSeconds(30)
		while ((Get-Date) -lt $Край -and -not (ПроверитьМок)) { Start-Sleep -Milliseconds 500 }
		if (ПроверитьМок) { Написать "мок-сервер поднят (PID $($МокПроцесс.Id))" } else { Написать 'мок-сервер не поднялся' }
	} else {
		Написать 'мок-сервер не найден: тесты с моделью упадут'
	}
} else {
	Написать 'мок-сервер уже работает'
}

# 2. Открываем сессию MCP: сервер отдает идентификатор в заголовке ответа.
$Заголовки = @{ 'Accept' = 'application/json, text/event-stream' }
$Инициализация = @{
	jsonrpc = '2.0'
	id = 1
	method = 'initialize'
	params = @{
		protocolVersion = '2025-11-25'
		capabilities = @{}
		clientInfo = @{ name = 'быстрые-тесты'; version = '1.0' }
	}
} | ConvertTo-Json -Depth 6
$Ответ = Invoke-WebRequest -UseBasicParsing -Method Post -Uri $Адрес `
	-Body ([System.Text.Encoding]::UTF8.GetBytes($Инициализация)) `
	-ContentType 'application/json; charset=utf-8' -Headers $Заголовки -TimeoutSec 60
$Номер = $Ответ.Headers['mcp-session-id']
if (-not $Номер) { throw 'сервер не выдал mcp-session-id' }
$Заголовки['mcp-session-id'] = $Номер
Invoke-WebRequest -UseBasicParsing -Method Post -Uri $Адрес `
	-Body '{"jsonrpc":"2.0","method":"notifications/initialized"}' `
	-ContentType 'application/json' -Headers $Заголовки -TimeoutSec 30 | Out-Null

function ПрочитатьОтвет($Ответ) {
	$Поток = $Ответ.RawContentStream
	$Поток.Position = 0
	$Читатель = New-Object System.IO.StreamReader($Поток, [System.Text.Encoding]::UTF8)
	return $Читатель.ReadToEnd()
}

function ПолучитьДанные([string] $Текст) {
	$Строки = $Текст -split "`n" | Where-Object { $_ -like 'data: *' }
	if (-not $Строки) { return $null }
	$Последняя = ($Строки | Select-Object -Last 1).Substring(6)
	return $Последняя | ConvertFrom-Json
}

$script:Идентификатор = 10
function Вызвать([string] $Инструмент, [hashtable] $Аргументы) {
	$script:Идентификатор = $script:Идентификатор + 1
	$Тело = @{
		jsonrpc = '2.0'
		id = $script:Идентификатор
		method = 'tools/call'
		params = @{ name = $Инструмент; arguments = $Аргументы }
	} | ConvertTo-Json -Depth 8
	$Ответ = Invoke-WebRequest -UseBasicParsing -Method Post -Uri $Адрес `
		-Body ([System.Text.Encoding]::UTF8.GetBytes($Тело)) `
		-ContentType 'application/json; charset=utf-8' -Headers $Заголовки -TimeoutSec 180
	$Данные = ПолучитьДанные (ПрочитатьОтвет $Ответ)
	if ($Данные.error) { throw "ошибка $Инструмент : $($Данные.error.message)" }
	if (-not $Данные.result) { return '' }
	if (-not $Данные.result.content) { return ($Данные.result | ConvertTo-Json -Depth 6) }
	return (($Данные.result.content | ForEach-Object { $_.text }) -join "`n")
}

# 3. Освобождаем базу: завершаем сессии клиентов, оставляя агента конфигуратора.
try {
	$Сессии = Вызвать 'infobase_sessions' @{
		projectName = $Проект; applicationId = $Приложение
		action = 'terminate'; all = $true; confirm = $true
	}
	if ($Сессии -match 'terminatedCount[^0-9]*(\d+)') { Написать "завершено сессий: $($Matches[1])" }
} catch {
	Написать "сессии не завершены: $($_.Exception.Message)"
}

# 3.1. Автономный сервер: если он не поднят, клиент молча висит на подключении
# к /WS и отчет не появляется. Порт берем у живого процесса 1cv8s.
function НайтиПортСервера {
	$Сервер = Get-Process ibsrv -ErrorAction SilentlyContinue | Select-Object -First 1
	if (-not $Сервер) { $Сервер = Get-Process 1cv8s -ErrorAction SilentlyContinue | Select-Object -First 1 }
	if (-not $Сервер) { return 0 }
	$Слушатель = Get-NetTCPConnection -State Listen -OwningProcess $Сервер.Id -ErrorAction SilentlyContinue |
		Sort-Object LocalPort | Select-Object -First 1
	if (-not $Слушатель) { return 0 }
	return [int]$Слушатель.LocalPort
}

$Порт = НайтиПортСервера
if ($Порт -eq 0) {
	Написать 'поднимаю автономный сервер'
	Вызвать 'standalone_server' @{ projectName = $Проект; applicationId = $Приложение; action = 'start' } | Out-Null
	$Край = (Get-Date).AddSeconds(180)
	while ((Get-Date) -lt $Край) {
		$Порт = НайтиПортСервера
		if ($Порт -gt 0) { break }
		Start-Sleep -Seconds 3
	}
	if ($Порт -eq 0) { throw 'автономный сервер не поднялся' }
}
Написать "сервер слушает порт $Порт"
# 4. Обновление базы по требованию.
# Важно: обновлять нужно и основной проект, и проект тестов, иначе в базе остается
# старая версия расширения тестов и правки тестов не видны.
if ($Обновить) {
	Написать 'обновляю базу'
	$Обновление = Вызвать 'update_database' @{
		projectName = $Проект; applicationId = $Приложение; confirm = $true; waitSeconds = 45
	}
	$ОбновлениеТестов = Вызвать 'update_database' @{
		projectName = $ПроектТестов; applicationId = $Приложение; confirm = $true; waitSeconds = 45
	}
	if ($ОбновлениеТестов -match 'Database updated successfully' -or $ОбновлениеТестов -match '"stateAfter":"UPDATED"') {
		Написать 'расширение тестов в базе обновлено'
	}
	$ИдентификаторЗадания = [regex]::Match($Обновление, 'jobId":\s*"([0-9a-f\-]+)"')
	if ($Обновление -match 'Database updated successfully' -or $Обновление -match '"stateAfter":"UPDATED"') {
		Написать 'база обновлена'
	} elseif ($ИдентификаторЗадания.Success) {
		Написать "обновление идет заданием $($ИдентификаторЗадания.Groups[1].Value)"
	}
}

# 4.1. Диалоги EDT: модальное «Обновить конфигурацию информационной базы?» держит
# клиента и прогон выглядит зависшим. Отвечаем на такие диалоги до запуска.
function ОтветитьНаДиалоги {
	for ($Номер = 0; $Номер -lt 3; $Номер++) {
		$Текст = Вызвать 'edt_dialog' @{ action = 'list' }
		$Данные = $null
		try { $Данные = $Текст | ConvertFrom-Json } catch { return }
		if (-not $Данные.dialogs -or @($Данные.dialogs).Count -eq 0) { return }
		$Диалог = @($Данные.dialogs)[0]
		if (-not $Диалог.answerable) { Написать "диалог без кнопок: $($Диалог.title)"; return }
		$Кнопки = @($Диалог.buttons)
		$Кнопка = $Кнопки | Where-Object { $_ -match 'Обновить и запустить' } | Select-Object -First 1
		if (-not $Кнопка) { $Кнопка = $Кнопки | Where-Object { $_ -match 'Dynamic update|Повторить|Retry|^OK$' } | Select-Object -First 1 }
		if (-not $Кнопка) { Написать "не знаю, что нажать: $($Диалог.title) — кнопки: $($Кнопки -join ', ')"; return }
		Вызвать 'edt_dialog' @{ action = 'press'; dialogId = $Диалог.dialogId; button = $Кнопка } | Out-Null
		Написать "диалог «$($Диалог.title)» закрыт кнопкой «$Кнопка»"
	}
}

ОтветитьНаДиалоги
$НачалоПрогонаДляДиалогов = Get-Date

# 5. Запускаем тесты: обновление уже сделано, поэтому updateBeforeLaunch выключен.
$АргументыЗапуска = @{
	projectName = $Проект
	launchConfigurationName = $Настройка
	updateBeforeLaunch = $false
	timeout = 40
}
if ($ФайлТестов -ne '' -and (Test-Path $ФайлТестов)) {
	$Тесты = @(Get-Content $ФайлТестов -Encoding UTF8 | Where-Object { $_.Trim() })
}
if ($Тесты.Count -gt 0) { $АргументыЗапуска['tests'] = @($Тесты); Написать "тестов в наборе: $($Тесты.Count)" }
if ($Модули.Count -gt 0) { $АргументыЗапуска['modules'] = @($Модули) }

$НачалоПрогона = Get-Date
$Результат = Вызвать 'run_yaxunit_tests' $АргументыЗапуска
$Совпадение = [regex]::Match($Результат, 'jobId="([0-9a-f\-]+)"')
if (-not $Совпадение.Success) {
	$ПерваяСтрока = ($Результат -split "`n" | Where-Object { $_.Trim() } | Select-Object -First 1)
	Написать "ответ сервера: $ПерваяСтрока"
}

if ($Совпадение.Success) {
	$Задание = $Совпадение.Groups[1].Value
	Написать "прогон в задании $Задание, жду завершения"
	$Край = (Get-Date).AddSeconds($ТаймаутСекунд)
	$Состояние = 'running'
	while ((Get-Date) -lt $Край) {
		Start-Sleep -Seconds 5
		$Статус = Вызвать 'get_job_status' @{ jobId = $Задание; waitSeconds = 30 }
		if ($Статус -match 'status: (done|cancelled|failed)') { $Состояние = $Matches[1]; break }
		if ($Статус -match '"status":"(done|cancelled|failed)"') { $Состояние = $Matches[1]; break }
		ОтветитьНаДиалоги
		$Свежий = Get-ChildItem $КаталогОтчетов -Directory -Filter '_____YAXUnit_*' -ErrorAction SilentlyContinue |
			Where-Object { $_.LastWriteTime -gt $НачалоПрогона } |
			Where-Object { Test-Path (Join-Path $_.FullName 'junit.xml') } |
			Select-Object -First 1
		if ($Свежий) { $Состояние = 'done'; break }
	}
	Написать "состояние задания: $Состояние"
}

# 6. Итог берем из файла отчета: он одинаков и для быстрого, и для длинного прогона.
$Папка = Get-ChildItem $КаталогОтчетов -Directory -Filter '_____YAXUnit_*' -ErrorAction SilentlyContinue |
	Sort-Object LastWriteTime | Select-Object -Last 1
if (-not $Папка) { throw 'отчет не найден: прогон не состоялся' }
$Отчет = Join-Path $Папка.FullName 'junit.xml'
if (-not (Test-Path $Отчет)) { throw "отчет не найден: $Отчет" }
if ($НачалоПрогона -and (Get-Item $Отчет).LastWriteTime -lt $НачалоПрогона) {
	throw "прогон не дал нового отчета: последний отчет от $((Get-Item $Отчет).LastWriteTime.ToString('HH:mm:ss')), запуск в $($НачалоПрогона.ToString('HH:mm:ss'))"
}

$Данные = [xml](Get-Content $Отчет -Encoding UTF8)
$Наборы = $Данные.testsuites.testsuite
$ВсегоТестов = ($Наборы | Measure-Object -Property tests -Sum).Sum
$Падений = ($Наборы | Measure-Object -Property failures -Sum).Sum
$Ошибок = ($Наборы | Measure-Object -Property errors -Sum).Sum
Написать "наборов: $($Наборы.Count), тестов: $ВсегоТестов, падений: $Падений, ошибок: $Ошибок"
foreach ($Сбой in ($Наборы.testcase | Where-Object { $_.failure -or $_.error })) {
	$Текст = if ($Сбой.failure.message) { $Сбой.failure.message } else { $Сбой.error.message }
	Написать "проблема: $($Сбой.name) :: $Текст"
}
if ($Падений -gt 0 -or $Ошибок -gt 0) { exit 1 }
exit 0
