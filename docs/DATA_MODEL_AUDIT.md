# Аудит моделей данных и параметров измерений

Дата аудита: 2026-12-03  
Ветка: `refactor/core-ui-separation`

## 1. Область и метод

Проверены текущие модули `awavesq/`, пакет `awavesq/core/`, UI-адаптеры, основные структуры результатов и проектное хранилище. Это архитектурный аудит исходного состояния, а не утверждение о завершённой миграции. Численные алгоритмы и рабочие значения параметров в рамках аудита не менялись.

## 2. Краткий вывод

Разделение вычислительных алгоритмов уже начато, но единая независимая модель данных ещё отсутствует. Сейчас модели результатов и состояния распределены между вычислительными модулями, измерительными адаптерами и `main.py`. Между слоями часто передаются обычные словари `dict[str, Any]`, а проектный manifest не имеет типизированной схемы.

Это не мешает текущим 155 тестам проходить, но затрудняет замену UI, проверку совместимости формата проекта и независимое тестирование сценариев приложения.

## 3. Инвентаризация текущих моделей

| Модель / данные | Текущее место | Наблюдение |
|---|---|---|
| `CalibrationCurve` | `awavesq/calibration.py` | Frozen dataclass, но модуль одновременно отвечает за чтение файла и модель; массивы NumPy изменяемы, в конструкторе нет полной проверки/копирования входных массивов. |
| `MmmResult` | `awavesq/core/mmm.py` | Уже находится в core; содержит измерительные массивы и метаданные. Frozen dataclass не делает массивы неизменяемыми. |
| `SweepStimulus`, `TimingMarkers`, `SweepAnalysis`, `SweepSumResponse` | `awavesq/core/sweep.py` | Модели рядом с чистыми алгоритмами; массивы NumPy остаются изменяемыми. |
| `Biquad`, `CrossoverSolution` | `awavesq/filters.py` | Результаты расчёта фильтров определены рядом с алгоритмами, а не в общем слое моделей. |
| `AutoEQSolution` | `awavesq/autoeq.py` | Модель результата оптимизации смешана с модулем оптимизатора; содержит массивы и диагностическое сообщение. |
| `ValidationReport` | `awavesq/validation.py` | Модель отчёта содержит кортеж словарей `bands`, то есть схема отдельных полос не типизирована. |
| `TargetLevelRecommendation`, `TargetCoverageFit` | `awavesq/target_profiles.py` | Типизированные dataclass, но находятся рядом с алгоритмами подгонки целевого уровня. |
| `LevelMatch`, `LevelMatchSet` | `awavesq/level_matching.py` | Хорошие небольшие value objects; расположены в модуле расчёта. |
| `PhaseCandidateScore`, `PhaseOptimizationResult` | `awavesq/phase_optimizer.py` | Результаты фазовой оптимизации не централизованы. |
| `SpeakerWorkflowState` | `awavesq/speaker_workflow.py` | Независим от Qt и уже содержит логику инвалидации этапов, но вложенные данные — произвольные словари; mutable state, сериализация напрямую через `asdict`. |
| `InputDevice`, `OutputDevice`, `CaptureReport` | `awavesq/audio.py`, `awavesq/mmm.py` | Это инфраструктурные сведения об устройствах/захвате, им не место в доменных моделях. |
| Project manifest | `awavesq/projects.py` | Словарь без явной схемы и миграций; проектная логика, JSON I/O, файловые пути и глобальный текущий проект находятся в одном модуле. |
| DSP transfer package | `awavesq/dsp_transfer.py` | Пакет формируется как вложенный `dict[str, Any]`; в одном модуле находятся преобразование модели, проверка и экспорт в файлы. |

## 4. Архитектурные проблемы и приоритет

### P0 — произвольные словари на границах этапов

`SpeakerWorkflowState` типизирован только на верхнем уровне. `measurement`, `acoustic_crossover`, `target`, `digital_crossover`, элементы `peq`, `validation_history` и `transfer_status` передаются как произвольные словари. В результате имена ключей, единицы измерения, обязательные поля и версии схемы не закреплены одним контрактом.

**Риск:** опечатка/несогласованное имя ключа может проявиться только при переходе между этапами или экспорте DSP. Изменение структуры данных требует поиска строковых ключей по UI и нескольким модулям.

### P0 — состояние приложения и сценарии остаются в монолитном UI

`main.py` содержит около 4,5 тыс. строк, создаёт workers, управляет измерениями, переключает этапы, сохраняет состояние, запускает оптимизацию и обрабатывает результаты. Он напрямую импортирует большинство вычислительных модулей и хранилище проектов.

**Риск:** интерфейс остаётся фактическим координатором бизнес-сценариев. Замена Qt потребует переноса значительного объёма логики, а не только написания нового представления.

### P1 — нет отдельного общего слоя моделей

Dataclass результатов распределены по модулям алгоритмов. MMM и Sweep частично выделены в core, но `CalibrationCurve` импортируется из модуля, который одновременно выполняет файловый ввод-вывод. Другие модели результатов остаются в `filters.py`, `autoeq.py`, `validation.py`, `target_profiles.py` и т.д.

**Риск:** зависимость между вычислительными областями определяется местом реализации алгоритмов, а не стабильными контрактами данных.

### P1 — модель измерительной конфигурации не выделена

Параметры измерений передаются набором аргументов функций и значениями по умолчанию. Для MMM это, например, sample rate, длина записи, число усреднений, уровень сигнала, калибровка и опорная полоса. Для Sweep — sample rate, длительность/диапазон частот, уровень, каналы и параметры маркеров. В UI есть дополнительные настройки и предустановки.

**Риск:** единицы и допустимые диапазоны проверяются в разных местах; сложнее сериализовать точную конфигурацию измерения и воспроизвести его.

### P1 — модель результата не отделена от сериализации/представления

Результаты содержат массивы NumPy, диагностические строки и словари. Некоторые структуры удобны для текущего UI, но не определяют отдельный стабильный контракт для хранения, обмена или отображения.

**Риск:** UI может незаметно стать потребителем внутренних полей алгоритма, а изменение формата данных может затронуть проектное хранилище и экспорт.

### P2 — изменяемость массивов внутри frozen dataclass

`frozen=True` запрещает переназначить поле, но не запрещает менять элементы NumPy-массива. Входные массивы также не всегда копируются при создании моделей.

**Риск:** результат расчёта может быть изменён после создания без очевидного присваивания полю; тесты и кэширование становятся менее предсказуемыми.

### P2 — инфраструктурные модели находятся рядом с измерительной логикой

Device descriptors, отчёты аудиозахвата, пути, файлы и проектная конфигурация не сведены в слой адаптеров и DTO.

**Риск:** зависимость от конкретного backend/ОС просачивается в application contract.

## 5. Целевая структура

Предлагаемая структура без привязки к Qt:

```text
awavesq/
  domain/
    models/
      measurement.py       # конфигурации и метаданные измерений
      calibration.py       # CalibrationCurve и типы ориентации
      response.py          # частотные/комплексные отклики
      filters.py            # Biquad, crossover и PEQ value objects
      workflow.py           # SpeakerWorkflowState и этапы
      project.py            # Project, manifest, schema version
      results.py            # общие диагностические/статусные типы
    enums.py
    validation.py           # доменные проверки инвариантов
  core/
    mmm.py
    sweep.py
    autoeq.py
    crossover.py
    phase.py
  application/
    dto/
    ports/
    use_cases/
  infrastructure/
    audio/
    storage/
    dsp_export/
  ui/
    ...
```

Это целевая карта, а не указание механически переносить все файлы. Чистые математические функции могут оставаться в `core`; доменные модели не должны импортировать Qt, sounddevice, файловые адаптеры или UI.

## 6. Рекомендуемые контракты данных

Сначала ввести следующие типизированные модели. Они должны описывать уже существующие параметры и значения, а не менять их.

1. `MmmMeasurementConfig`: sample rate, requested duration/record samples, averages, stimulus level dBFS, normalization band Hz, segment length, hop length, calibration reference.
2. `SweepMeasurementConfig`: sample rate, sweep duration, start/end Hz, level dBFS, sweep channel, marker configuration and timing settings.
3. `CalibrationCurve`: frequency axis Hz, correction dB, source metadata, orientation when known.
4. `FrequencyResponse`: frequency axis Hz, magnitude dB, optional phase radians, optional coherence/group delay and provenance.
5. `PeqFilter` / `BiquadCoefficients`: filter kind, frequency Hz, gain dB, Q, slope and coefficients, with distinction between design parameters and realized coefficients.
6. `CrossoverConfig` and `CrossoverResult`: acoustic target settings distinct from digital filter implementation.
7. `SpeakerWorkflowState`: typed references to measurement, target, crossover, PEQ, level, delay, polarity and validation records; retain existing invalidation rules.
8. `ProjectManifest`: explicit schema version, project metadata, typed measurement references, relative paths and migration policy.
9. `ValidationBandResult` and `ValidationReport`: replace dictionaries inside `bands` with typed records.
10. `DspTransferPackage`: typed export DTO created from domain state; JSON/CSV/TSV generation becomes a separate serializer/adapter.

All frequency, time, level and phase fields must retain explicit units in their names. Arrays should be validated for shape, finite values and monotonic frequency axes at construction boundaries. Where immutability matters, models should own defensive copies; read-only NumPy flags can be applied after compatibility impact is tested.

## 7. Безопасный порядок миграции

1. **Characterization:** добавить тесты сериализации/десериализации текущего manifest и текущих workflow payloads; зафиксировать реальные ключи и значения. Не менять существующие значения по умолчанию.
2. **Domain models:** вынести модели без изменения алгоритмов; временно оставить re-export из прежних модулей.
3. **Measurement configs:** создать typed config из текущих аргументов MMM/Sweep; старые функции оставить совместимыми фасадами.
4. **Workflow state:** типизировать вложенные структуры и добавить явные версии payload; реализовать загрузку старых словарей через адаптер миграции.
5. **Project persistence:** отделить ProjectRepository/JSON serializer от моделей; сохранить `awavesq-project.json` версии 1 и добавить миграции только при необходимости.
6. **Application DTO/ports:** определить контракты между UI и сценариями; UI перестаёт собирать произвольные словари и вызывать алгоритмы напрямую.
7. **UI migration:** переводить вкладки и workers на application API; оставить Qt только в `awavesq/ui` и композиционном корне.
8. **Deep audit:** проверить import graph, отсутствие UI/backend imports в domain/core/application, schema round-trip, legacy project compatibility и численное совпадение.

## 8. Ограничения миграции

- Не менять параметры MMM/Sweep, фильтров, кроссоверов, AutoEQ, фазового сведения и уровня без отдельного согласования.
- Не менять формат существующих проектов и экспортов без мигратора и тестов совместимости.
- Не удалять старые импорты до завершения перевода UI и тестов.
- Не создавать установочную сборку до полного разделения UI/Core.
- Успешный CI подтверждает прохождение тестов, но не подтверждает физическую точность измерений в автомобиле.

## 9. Текущее решение аудита

Аудит выявил, что следующий безопасный шаг — **сначала зафиксировать контракт существующих данных и сериализации**, а затем выделить модели в `awavesq/domain/models/`. Начинать с массовой замены словарей в `main.py` небезопасно: до этого необходимо покрыть текущие payloads и manifest тестами round-trip, иначе можно потерять совместимость пользовательских проектов.
