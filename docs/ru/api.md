# Публичный API boncal

> **Роль.** Справочник по публичной поверхности: имена, типы, методы, исключения и их контракт.
> Сценарии работы — в [гиде](user-guide.md); модель календаря — в
> [модели календаря](calendar-model.md).
>
> Поверхность заморожена: `boncal.__all__` — это контракт, а не следствие реализации. Добавление
> имени в `__all__` — осознанная правка, а не побочный эффект.

## 1. Верхний уровень пакета

```python
import boncal
boncal.__version__            # '1.1.1'
boncal.__all__                # список ниже
```

`__all__` (16 имён): `Calendar`, `BonCalendar`, `BonConfig`, `BonDay`, `BON_DEFAULT`,
`RuleStatus`, `UnconfirmedRuleError`, `bon`, `TibetanDate`, `TibetanMonth`, `TibetanTradition`,
`TibetanYear`, `gregorian_to_tibetan`, `tibetan_calendar_for_year`, `tibetan_to_gregorian`,
`__version__`.

Командная строка: `python -m boncal ГГГГ-ММ-ДД` (либо `--losar ГГГГ`, `--month ГГГГ-ММ`,
`--year ГГГГ`) и консольный скрипт `boncal` (флаги `--observances-only`,
`--tradition {phugpa,tsurphu}`, `--shen`, `--json`, `--version`).

## 2. Ядро

### `TibetanTradition`

Перечисление вычислительных линий: `PHUGPA` и `TSURPHU`. Значение любого другого типа — отказ
`TypeError` на границе, а не молчаливое превращение в Цурпху.

### `TibetanDate`

Неизменяемый (`frozen=True`) именованный ответ о дне:

| поле | тип | смысл |
|---|---|---|
| `year` | `int` | год Хор-счёта |
| `month` | `int` | номер месяца (1–12) |
| `is_leap_month` | `bool` | месяц вставной |
| `day` | `int` | лунный день (1–30) |
| `is_leap_day` | `bool` | первый член удвоенной пары |
| `is_skipped` | `bool` | пропущенная лунная дата (григорианской даты нет) |
| `gregorian` | `date \| None` | гражданская дата; `None` только у пропущенного дня |
| `julian_day` | `int` | JDN, на котором держится арифметика |

Запись в любое поле — `FrozenInstanceError`.

### `TibetanMonth`

| поле | тип | смысл |
|---|---|---|
| `number` | `int` | номер месяца |
| `is_leap_month` | `bool` | месяц вставной |
| `days` | `tuple[TibetanDate, ...]` | дни месяца по порядку, включая пропущенные |

### `TibetanYear`

| поле | тип | смысл |
|---|---|---|
| `western_year` | `int` | григорианский год, по которому строился календарь |
| `tradition` | `TibetanTradition` | вычислительная линия |
| `months` | `tuple[TibetanMonth, ...]` | месяцы года (переменное число: все месяцы с хотя бы одной гражданской датой в году; 2026 — 13, 2024 — 14) |

Контейнеры — **кортежи**: сохранённая ссылка на возвращённый месяц или год не даёт испортить
индекс календаря. Это часть контракта, и она проверяется.

### `Calendar`

```python
Calendar(tradition: TibetanTradition = TibetanTradition.PHUGPA)
```

| член | контракт |
|---|---|
| `from_gregorian(g: date) -> TibetanDate` | дата → день; никогда не пропущенный |
| `to_gregorian(t: TibetanDate) -> date` | день → дата; `ValueError`, если ярлыка нет или день пропущен |
| `find_gregorian(year: int, month: int, day: int, *, leap_month: bool = False) -> tuple[date, ...]` | ярлык → 0 (пропущен), 1 (обычный) или 2 (удвоенный) гражданские даты; `ValueError` при несуществующем вставном месяце или выходе за границы; `TypeError` на не-`int`/`bool` |
| `month(year: int, month: int, leap: bool = False) -> TibetanMonth` | месяц с пропусками и удвоениями |
| `year_calendar(western_year: int) -> TibetanYear` | все месяцы вокруг года (число **переменно**: 13 для 2026, 14 для 2024); годы `3…9997`, иначе `ValueError` |
| `attested_range() -> list[int]` | годы с внешней сверкой (§5) |
| `tradition` | свойство: чтение и запись; запись сбрасывает кэш, значение проверяется |
| `built_years` | годы, уже построенные этим экземпляром (кэш экземпляра) |

**Конкурентность.** Общий экземпляр `Calendar` не рассчитан на потокобезопасность; контракт —
последовательное использование, отдельные экземпляры или внешняя синхронизация.

### Низкоуровневые функции ядра

```python
gregorian_to_tibetan(g: date, tradition=TibetanTradition.PHUGPA) -> TibetanDate
tibetan_to_gregorian(t: TibetanDate, tradition=TibetanTradition.PHUGPA) -> date
tibetan_calendar_for_year(western_year: int, tradition=TibetanTradition.PHUGPA) -> TibetanYear
```

Используют ту же арифметику. Фасад добавляет индексы, кэш, границы входных значений и явные
отказы; политика крайних случаев не обязана совпадать с низкоуровневыми функциями.
Для документированного высокоуровневого контракта используйте `Calendar`.

## 3. Бонский слой

```python
BonCalendar(
    config: BonConfig | None = None,
    tradition: TibetanTradition | None = None,
    calendar: Calendar | None = None,
)
```

`None` выбирает `BON_DEFAULT` для `config` и `TibetanTradition.PHUGPA` для `tradition`, если
`calendar` не передан. Если передан `calendar`, используется его традиция; передача `calendar`
вместе с конфликтующим явным `tradition` поднимает `ValueError`, а значение не из
`TibetanTradition` — `TypeError`. Результат разрешённого вызова `shen_month()` —
обычный `int`, без встроенного статуса: `bon.SHEN_NUMBERING_STATUS` доступен отдельно.
При отображении результата вызывающий код должен сохранять пометку гипотезы.

| член | контракт |
|---|---|
| `day(g: date) -> BonDay` | бонский день поверх ответов ядра |
| `days(start: date, end: date, *, observances_only: bool = False) -> tuple[BonDay, ...]` | включительный диапазон `[start, end]`, опционально только особые дни (`is_losar`, `monthly`, `annual`); отказ на дне без метки и `start > end` (`ValueError`) или `datetime` (`TypeError`) |
| `losar(bon_year_number: int) -> date` | первый календарный день бонского года |
| `published_losar_dates() -> Mapping[int, date]` | опубликованные даты Нового года |
| `shen_month(horda_month: int, *, accept_unconfirmed: bool = False) -> int` | нумерация Shen; без opt-in — `UnconfirmedRuleError` |

`BonDay` — неизменяемый ответ: `gregorian`, `horda` (`TibetanDate`), `bon_year`, `is_losar`,
`month_names`, `month_naming` (`RuleStatus`), `monthly` и `annual` (кортежи записей практик).

Модуль `boncal.bon` — данные и функции пресета без фасада: `zhang_zhung_losar`, `bon_year`,
`year_name`, `month_name`, `observances`, `annual_cycle`, `anniversary`, `anchor_position`,
`month_naming_status`, `shen_month`. Каждая запись практики несёт `source` и `status`.

### `RuleStatus`

`CONFIRMED` / `HYPOTHESIS` / `DISPUTED` — подтверждённость правила источником.

### `UnconfirmedRuleError`

Наследник `RuntimeError`. Поднимается, когда запрошено правило, не подтверждённое открытым
источником, без явного `accept_unconfirmed=True`.

### `BonConfig` и `BON_DEFAULT`

Конфигурация пресета: стартовый месяц года, соответствие «животное → месяц», сдвиг нумерации
Shen, опубликованные и выведенные даты Нового года, источник. `BON_DEFAULT` — конфигурация по
умолчанию; собственный `BonConfig` подставляется в `BonCalendar` и функции `bon`.

**Граница неизменяемости.** `BonConfig` — frozen-dataclass, а его mapping-поля — read-only
представления (`MappingProxyType`) над модульными исходными словарями в `boncal.bon`
(`MONTH_ANIMAL_FIRST`, `PUBLISHED_ZZ_LOSAR_DATES`, `DERIVED_ZZ_LOSAR_DATES`). Представления
отклоняют запись через себя, но **отражают последующие мутации этих исходных словарей**: мутация
`boncal.bon.MONTH_ANIMAL_FIRST` в рантайме меняет то, что читает уже созданный default-config. Это
намеренный дизайн единственного источника, а не snapshot-неизменяемость. Относитесь к исходным
словарям `boncal.bon` как к внутренней конфигурации и не мутируйте их; настоящая
snapshot-неизменяемость потребовала бы копирования mappings и является решением о совместимости за
мейнтейнерами (семантика здесь не меняется).

## 4. Что вместо пустого ответа

Там, где «ничего» читалось бы как ложное утверждение, API отказывает, а не отвечает пусто:

| ситуация | ответ |
|---|---|
| нет ярлыка в календаре / пропущенный лунный день в `to_gregorian()` (`find_gregorian()` возвращает `()`) | `ValueError` |
| год вне `3…9997` | `ValueError` с названным диапазоном |
| неподтверждённое правило без opt-in | `UnconfirmedRuleError` |
| неверный тип традиции | `TypeError` |
| нет ни артефактов сверки, ни манифеста | `FileNotFoundError` |

## 5. `attested_range()`: откуда берётся ответ

- в дереве проекта перечень выжимается из паспортов артефактов сверки — он меняется вместе с ними,
  а не вписан в код;
- в собранном пакете артефактов нет, поэтому ответ берётся из компактного манифеста, который едет
  с колесом;
- если нет ни того, ни другого — `FileNotFoundError`, а не пустой список.

Год в перечне означает «сверено хотя бы что-то за этот год», а не «год закрыт целиком». Подробнее
— [источники и границы](sources-and-limitations.md).
