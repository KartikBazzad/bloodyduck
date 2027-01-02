# All functions

Every function, with an example and what it gives. Put `select` in front of an example to run it. How
to use them together, in windows and with filters, is in the [SQL reference](SQL.md#functions).

- [Numbers](#numbers) · [Powers, logs and angles](#powers-logs-and-angles) · [Bits and bases](#bits-and-bases)
- [Text](#text) · [Searching text](#searching-text) · [Regular expressions](#regular-expressions) · [Binary data and hashes](#binary-data-and-hashes)
- [Dates and times](#dates-and-times) · [Making and showing dates](#making-and-showing-dates) · [Intervals and time zones](#intervals-and-time-zones)
- [Lists](#lists) · [Structs](#structs) · [Maps](#maps) · [JSON](#json)
- [Aggregates](#aggregates) · [Window functions](#window-functions) · [NULL, choice and the rest](#null-choice-and-the-rest)

## Numbers

| Function | Does | Example | Result |
|---|---|---|---|
| `abs(x)` | The number without its sign | `abs(-4.5)` | `4.5` |
| `sign(x)` | -1, 0 or 1 | `sign(-4.5)` | `-1` |
| `round(x, n)` | Rounds to `n` places, or to a whole number. A minus rounds to tens, hundreds and so on | `round(1234.567, 1)` | `1234.6` |
| `trunc(x, n)` | Cuts off everything after `n` places, or after the point | `trunc(-4.7)` | `-4` |
| `floor(x)` | The next whole number down | `floor(-4.2)` | `-5` |
| `ceil(x)` | The next whole number up. Also `ceiling` | `ceil(4.2)` | `5` |
| `even(x)` | The next even number away from zero | `even(2.1)` | `4.0` |
| `greatest(a, b, ...)` | The largest of its arguments. It skips NULLs | `greatest(3, 7, null)` | `7` |
| `least(a, b, ...)` | The smallest of them | `least(3, 7, null)` | `3` |
| `gcd(a, b)` | The greatest common divisor. Also `greatest_common_divisor` | `gcd(42, 56)` | `14` |
| `lcm(a, b)` | The least common multiple. Also `least_common_multiple` | `lcm(4, 6)` | `12` |
| `factorial(n)` | 1 × 2 × ... × `n`, for `n` up to 20 | `factorial(5)` | `120` |
| `fmod(a, b)` | What is left after dividing, as a DOUBLE | `fmod(7.5, 2)` | `1.5` |
| `fdiv(a, b)` | Divides and rounds down, as a DOUBLE | `fdiv(7.5, 2)` | `3.0` |
| `add(a, b)` `subtract(a, b)` `multiply(a, b)` `divide(a, b)` `mod(a, b)` | The same as `+ - * //` and `%` | `mod(7, 3)` | `1` |
| `nextafter(a, b)` | The next DOUBLE after `a` in the direction of `b` | `nextafter(1::double, 2::double)` | `1.0000000000000002` |
| `isnan(x)` | Whether a DOUBLE is not a number | `isnan('nan'::double)` | `true` |
| `isinf(x)` | Whether it is infinite | `isinf('-inf'::double)` | `true` |
| `isfinite(x)` | Whether it is neither. Works for dates too | `isfinite(1.5::double)` | `true` |
| `signbit(x)` | Whether the sign is a minus, also of -0 | `signbit(-0.5::double)` | `true` |
| `random()` | A number from 0 to below 1, another one for each row | `random() < 1` | `true` |

## Powers, logs and angles

| Function | Does | Example | Result |
|---|---|---|---|
| `sqrt(x)` | The square root | `sqrt(2)` | `1.4142135623730951` |
| `cbrt(x)` | The cube root | `cbrt(27)` | `3.0` |
| `pow(x, y)` | `x` to the power of `y`, like `x ** y`. Also `power` | `pow(2, 10)` | `1024.0` |
| `exp(x)` | e to the power of `x` | `exp(1)` | `2.718281828459045` |
| `ln(x)` | The natural logarithm | `ln(10)` | `2.302585092994046` |
| `log(x)` `log10(x)` | The logarithm to base 10 | `log(1000)` | `3.0` |
| `log2(x)` | The logarithm to base 2 | `log2(1024)` | `10.0` |
| `log(b, x)` | The logarithm to base `b` | `log(3, 81)` | `4.0` |
| `gamma(x)` `lgamma(x)` | The gamma function, and its logarithm | `gamma(5)` | `24.0` |
| `pi()` | The number | `pi()` | `3.141592653589793` |
| `degrees(x)` `radians(x)` | Turns radians into degrees, and degrees into radians | `degrees(pi())` | `180.0` |
| `sin(x)` `cos(x)` `tan(x)` `cot(x)` | Of an angle in radians | `sin(radians(30))` | `0.49999999999999994` |
| `asin(x)` `acos(x)` `atan(x)` | The angle, in radians | `degrees(acos(0))` | `90.0` |
| `atan2(y, x)` | The angle of the point `x`, `y`, in all four quarters | `degrees(atan2(1, -1))` | `135.0` |
| `sinh(x)` `cosh(x)` `tanh(x)` `asinh(x)` `acosh(x)` `atanh(x)` | The hyperbolic functions | `tanh(1)` | `0.7615941559557649` |

## Bits and bases

| Function | Does | Example | Result |
|---|---|---|---|
| `xor(a, b)` | The bits that are in only one of them | `xor(6, 3)` | `5` |
| `bit_count(x)` | How many bits are 1 | `bit_count(255)` | `8` |
| `hex(x)` | A number, text or BLOB in base 16. Also `to_hex` | `hex(255)` | `FF` |
| `bin(x)` | In base 2. Also `to_binary` | `bin(10)` | `1010` |
| `to_base(x, base, length)` | In any base from 2 to 36, with zeros in front up to the length | `to_base(255, 36, 4)` | `0073` |

## Text

Places count from 1. What counts as a character is a Unicode code point.

| Function | Does | Example | Result |
|---|---|---|---|
| `length(s)` | How many characters it has. Also `len`, `char_length` and `character_length` | `length('Ruddy')` | `5` |
| `strlen(s)` | How many bytes in UTF-8. `octet_length` does it for a BLOB, and `bit_length` counts bits | `strlen('äöü')` | `6` |
| `lower(s)` | In small letters. Also `lcase` | `lower('Smew')` | `smew` |
| `upper(s)` | In capital letters. Also `ucase` | `upper('Smew')` | `SMEW` |
| `trim(s, chars)` | Without spaces at both ends, or without these characters. `ltrim` and `rtrim` do one end | `trim('--teal-', '-')` | `teal` |
| `lpad(s, n, with)` `rpad(s, n, with)` | Fills up to `n` characters, in front or behind. Longer text is cut | `lpad('7', 3, '0')` | `007` |
| `left(s, n)` `right(s, n)` | The first or last `n` characters. A minus leaves that many out | `right('mallard', 3)` | `ard` |
| `substr(s, from, n)` | `n` characters from a place, or all behind it. Also `substring` | `substr('mallard', 2, 3)` | `all` |
| `split_part(s, by, n)` | The part with this number | `split_part('2024-03-05', '-', 2)` | `03` |
| `replace(s, what, with)` | Replaces every occurrence | `replace('teal, teal', 'teal', 'smew')` | `smew, smew` |
| `translate(s, from, to)` | Replaces each character of `from` with the one at its place in `to` | `translate('12.5', '.', ',')` | `12,5` |
| `repeat(s, n)` | The text `n` times. Works for BLOBs and lists too | `repeat('qua', 3)` | `quaquaqua` |
| `reverse(s)` | From back to front | `reverse('teal')` | `laet` |
| `concat(a, b, ...)` | All of them in a row, without NULLs. `\|\|` gives NULL if one is | `concat('duck', null, 7)` | `duck7` |
| `concat_ws(by, a, b, ...)` | The same with something in between | `concat_ws(', ', 'teal', null, 'smew')` | `teal, smew` |
| `chr(n)` | The character with this number | `chr(129414)` | `🦆` |
| `ascii(s)` `unicode(s)` | The number of the first character. Also `ord` | `unicode('ä')` | `228` |

## Searching text

`LIKE`, `ILIKE` and the other [operators](SQL.md#operators) search too.

| Function | Does | Example | Result |
|---|---|---|---|
| `contains(s, part)` | Whether the part occurs. For lists, whether the value is in it | `contains('mallard', 'all')` | `true` |
| `starts_with(s, part)` | Whether it begins with it. Also `prefix` | `starts_with('mallard', 'mal')` | `true` |
| `ends_with(s, part)` | Whether it ends with it. Also `suffix` | `ends_with('mallard', 'ard')` | `true` |
| `strpos(s, part)` | Where the part begins, or 0. Also `instr` | `strpos('mallard', 'lard')` | `4` |
| `levenshtein(a, b)` | How many changes of one character lead from one to the other. Also `editdist3` | `levenshtein('teal', 'seals')` | `2` |
| `hamming(a, b)` | At how many places two texts of the same length differ. Also `mismatches` | `hamming('teal', 'seal')` | `1` |
| `jaccard(a, b)` | How alike the sets of their characters are, from 0 to 1 | `jaccard('teal', 'seal')` | `0.6` |

## Regular expressions

The [reference](SQL.md#regular-expressions) has the syntax of patterns and the options.

| Function | Does | Example | Result |
|---|---|---|---|
| `regexp_matches(s, pattern)` | Whether the pattern occurs, like `~` | `regexp_matches('NL-4711', '\d+')` | `true` |
| `regexp_full_match(s, pattern)` | Whether it is the whole text | `regexp_full_match('NL-4711', '\d+')` | `false` |
| `regexp_extract(s, pattern, group)` | The first match, or one of its groups | `regexp_extract('NL-4711', '([A-Z]+)-(\d+)', 2)` | `4711` |
| `regexp_extract_all(s, pattern, group)` | All matches, as a list | `regexp_extract_all('4 teal, 12 coot', '\d+')` | `[4, 12]` |
| `regexp_replace(s, pattern, with, options)` | Replaces the first match, or all with the option `'g'` | `regexp_replace('a1b22', '\d+', '#', 'g')` | `a#b#` |
| `string_split_regex(s, pattern)` | What is between the matches, as a list. Also `str_split_regex` and `regexp_split_to_array` | `string_split_regex('teal, smew;coot', '[,;] *')` | `[teal, smew, coot]` |
| `regexp_escape(s)` | A pattern that matches exactly this text | `regexp_escape('1.5')` | `1\.5` |

## Binary data and hashes

| Function | Does | Example | Result |
|---|---|---|---|
| `encode(s)` | Text as a BLOB, in UTF-8 | `encode('tä')` | `t\xC3\xA4` |
| `decode(b)` | The other way round | `decode('teal'::blob)` | `teal` |
| `to_base64(b)` | As Base64. Also `base64` | `to_base64('teal'::blob)` | `dGVhbA==` |
| `from_base64(s)` | The bytes of such a text | `from_base64('dGVhbA==')` | `teal` |
| `unhex(s)` | The bytes of a text in base 16. Also `from_hex` | `unhex('7465')` | `te` |
| `octet_length(b)` | How many bytes it has | `octet_length('\xFF\x00'::blob)` | `2` |
| `md5(x)` | The MD5 of a text or BLOB | `md5('teal')` | `3c4184e82bb3be8fa32669800fb7373c` |
| `sha1(x)` | The SHA-1 | `sha1('teal')` | `03e06c4b7a097e464b3b18a5314bb6b96855b6c4` |
| `sha256(x)` | The SHA-256 | `left(sha256('teal'), 16)` | `2655399acf997bc2` |

## Dates and times

The parts of a date are `year`, `quarter`, `month`, `week`, `day`, `hour`, `minute`, `second`, `millisecond`, `microsecond`, `decade`,
`century`, `millennium`, and for reading also `dow`, `isodow`, `doy`, `isoyear`, `yearweek` and `epoch`.

| Function | Does | Example | Result |
|---|---|---|---|
| `date_part(part, t)` | One part, as a number. Also `datepart` and `extract(year from t)` | `date_part('week', date '2024-03-05')` | `10` |
| `year(t)` `month(t)` `day(t)` `hour(t)` `dayofweek(t)` `epoch(t)` and so on | Each part is a function too | `dayofweek(date '2024-03-05')` | `2` |
| `dayname(t)` `monthname(t)` | The name of the day or month, in English | `dayname(date '2024-03-05')` | `Tuesday` |
| `date_trunc(part, t)` | The start of the year, month, hour and so on. Also `datetrunc` | `date_trunc('month', date '2024-03-05')` | `2024-03-01 00:00:00` |
| `time_bucket(width, t)` | The start of the interval that `t` is in, for any width | `time_bucket(interval '15 minutes', timestamp '2024-03-05 18:40:00')` | `2024-03-05 18:30:00` |
| `date_diff(part, a, b)` | How many borders of this kind are between them. Also `datediff` | `date_diff('month', date '2024-01-31', date '2024-02-01')` | `1` |
| `date_sub(part, a, b)` | How many whole ones are between them. Also `datesub` | `date_sub('month', date '2024-01-31', date '2024-02-01')` | `0` |
| `date_add(t, interval)` | The same as `t + interval` | `date_add(date '2024-01-31', interval 1 month)` | `2024-02-29 00:00:00` |
| `last_day(t)` | The last day of the month | `last_day(date '2024-02-05')` | `2024-02-29` |
| `now()` | The moment the statement began, with time zone. Also `current_timestamp`, `transaction_timestamp()` and `get_current_timestamp()` | `now() = current_timestamp` | `true` |
| `today()` | The date at that moment. Also `current_date` | `today() = current_date` | `true` |
| `current_time` | The time at that moment. Also `localtime`, `current_localtime()` and `get_current_time()`. `current_localtimestamp()` and `localtimestamp` have the date too | `current_time = localtime` | `true` |

## Making and showing dates

`strftime` and `strptime` know the usual codes, such as `%Y %m %d %H %M %S`, `%f` for microseconds, `%b` and `%B` for months, and
`%a` and `%A` for days.

| Function | Does | Example | Result |
|---|---|---|---|
| `strftime(t, format)` | A date or time as text | `strftime(date '2024-03-05', '%a, %d %B %Y')` | `Tue, 05 March 2024` |
| `strptime(s, format)` | Text as a TIMESTAMP. `try_strptime` gives NULL if it does not fit | `strptime('5.3.2024', '%d.%m.%Y')` | `2024-03-05 00:00:00` |
| `make_date(y, m, d)` | A date from its parts | `make_date(2024, 3, 5)` | `2024-03-05` |
| `make_time(h, m, s)` | A time from its parts | `make_time(18, 30, 2.5)` | `18:30:02.5` |
| `make_timestamp(y, m, d, h, min, s)` | A TIMESTAMP from its parts, or from microseconds since 1970 | `make_timestamp(2024, 3, 5, 18, 30, 0)` | `2024-03-05 18:30:00` |
| `make_timestamp_ms(n)` | From milliseconds since 1970 | `make_timestamp_ms(1709663400000)` | `2024-03-05 18:30:00` |
| `make_timestamptz(y, m, d, h, min, s, zone)` | A moment, from what a clock in the zone shows | `make_timestamptz(2024, 3, 5, 18, 30, 0, 'UTC') at time zone 'UTC'` | `2024-03-05 18:30:00` |
| `to_timestamp(n)` | A moment from seconds since 1970 | `to_timestamp(1709663400) at time zone 'UTC'` | `2024-03-05 18:30:00` |
| `epoch_ms(t)` `epoch_us(t)` `epoch_ns(t)` | Milli-, micro- or nanoseconds since 1970. `epoch_ms` of a number goes the other way | `epoch_ms(timestamp '2024-03-05 18:30:00')` | `1709663400000` |

## Intervals and time zones

| Function | Does | Example | Result |
|---|---|---|---|
| `to_years(n)` `to_months(n)` `to_days(n)` `to_hours(n)` `to_seconds(n)` and so on | An interval of this length. Also `to_microseconds`, `to_milliseconds`, `to_minutes`, `to_weeks`, `to_quarters`, `to_decades`, `to_centuries` and `to_millennia` | `to_hours(30)` | `30:00:00` |
| `age(a, b)` | From `b` to `a` in years, months and days. With one argument, until today | `age(date '2024-03-01', date '2023-01-15')` | `1 year 1 month 17 days` |
| `normalized_interval(i)` | Turns 24 hours into a day and 30 days into a month | `normalized_interval(interval '36 hours')` | `1 day 12:00:00` |
| `timezone(zone, t)` | The same as `t AT TIME ZONE zone` | `timezone('Asia/Tokyo', timestamptz '2024-03-05 12:00:00Z')` | `2024-03-05 21:00:00` |
| `timezone_hour(t)` `timezone_minute(t)` | How far the zone of the session is from UTC at that moment. `timezone(t)` gives seconds | `timezone_hour(timestamptz '2024-03-05 12:00:00Z') between -12 and 14` | `true` |

## Lists

Places count from 1, and from the end with a minus. All that begin with `list_` can also be written with `array_`, except the aggregates.

| Function | Does | Example | Result |
|---|---|---|---|
| `list_value(a, b, ...)` | A list of these, like `[a, b]`. Also `list_pack` | `list_value(1, 2)` | `[1, 2]` |
| `range(from, to, step)` | Numbers or times, without the end | `range(0, 10, 3)` | `[0, 3, 6, 9]` |
| `generate_series(from, to, step)` | The same with the end | `generate_series(1, 4)` | `[1, 2, 3, 4]` |
| `len(l)` | How many elements it has. Also `list_length` | `len([4, 0, 9])` | `3` |
| `list_extract(l, n)` | One element, like `l[n]`. Also `list_element` | `list_extract([4, 0, 9], -1)` | `9` |
| `list_first(l)` `list_last(l)` | The first or last one | `list_first([4, 0, 9])` | `4` |
| `list_slice(l, from, to, step)` | Some in a row, like `l[from:to]` | `list_slice([4, 0, 9, 7], 2, 3)` | `[0, 9]` |
| `list_select(l, places)` | The elements at these places | `list_select(['a', 'b', 'c'], [3, 1])` | `[c, a]` |
| `list_where(l, mask)` | The elements where the mask is true | `list_where([4, 0, 9], [true, false, true])` | `[4, 9]` |
| `list_filter(l, lambda)` | The elements for which the lambda is true. Also `filter` | `list_filter([4, 0, 9], lambda x: x > 3)` | `[4, 9]` |
| `list_transform(l, lambda)` | The lambda of each element. Also `list_apply` and `apply` | `list_transform([1, 2], lambda x: x * 10)` | `[10, 20]` |
| `list_reduce(l, lambda, start)` | Goes through the list with the result so far. Also `reduce` | `list_reduce([1, 2, 3], lambda a, b: a * 10 + b)` | `123` |
| `list_contains(l, x)` | Whether `x` is in it, like `x IN l`. Also `list_has` | `list_contains([4, 0, 9], 9)` | `true` |
| `list_position(l, x)` | Where `x` is, or NULL. Also `list_indexof` | `list_position([4, 0, 9], 9)` | `3` |
| `list_has_any(a, b)` | Whether they share an element, like `&&` | `list_has_any([1, 2], [2, 3])` | `true` |
| `list_has_all(a, b)` | Whether `a` has all of `b`, like `@>` | `list_has_all([1, 2], [2, 3])` | `false` |
| `list_concat(a, b)` | One behind the other, like `\|\|`. Also `list_cat` | `list_concat([1, 2], [3])` | `[1, 2, 3]` |
| `list_append(l, x)` | With `x` at the end. Also `list_push_back` | `list_append([1, 2], 3)` | `[1, 2, 3]` |
| `list_prepend(x, l)` | With `x` in front. `list_push_front(l, x)` has them the other way round | `list_prepend(0, [1, 2])` | `[0, 1, 2]` |
| `list_pop_back(l)` `list_pop_front(l)` | Without the last or first one | `list_pop_back([1, 2, 3])` | `[1, 2]` |
| `list_resize(l, n, with)` | Cuts or fills it to `n` elements | `list_resize([1], 3, 0)` | `[1, 0, 0]` |
| `list_intersect(a, b)` | What is in both | `list_intersect([1, 2, 3], [3, 2])` | `[3, 2]` |
| `flatten(l)` | One list from a list of lists | `flatten([[1, 2], [3]])` | `[1, 2, 3]` |
| `list_sort(l, order, nulls)` | Sorted. `'desc'` and `'nulls first'` change how | `list_sort([4, 0, 9], 'desc')` | `[9, 4, 0]` |
| `list_reverse_sort(l)` | Sorted from large to small | `list_reverse_sort([4, 0, 9])` | `[9, 4, 0]` |
| `list_grade_up(l)` | The places of its elements in the order of their size | `list_grade_up([4, 0, 9])` | `[2, 1, 3]` |
| `list_reverse(l)` | From back to front | `list_reverse([4, 0, 9])` | `[9, 0, 4]` |
| `list_distinct(l)` | Each value once, without NULLs | `list_distinct([1, 2, 1])` | `[1, 2]` |
| `list_unique(l)` | How many different values there are | `list_unique([1, 2, 1])` | `2` |
| `list_aggregate(l, name)` | An aggregate over its elements. Also `list_aggr`. Most have a function too, such as `list_sum`, `list_avg`, `list_min`, `list_max` and `list_median` | `list_sum([4, 0, 9])` | `13` |
| `array_to_string(l, by)` | As text, with something in between. Also `list_to_string` | `array_to_string(['teal', 'smew'], '+')` | `teal+smew` |
| `string_split(s, by)` | Cuts text into a list. Also `str_split`, `split` and `string_to_array` | `string_split('teal,smew', ',')` | `[teal, smew]` |
| `list_distance(a, b)` | How far two vectors are apart | `list_distance([0, 0], [3, 4])` | `5.0` |
| `list_cosine_similarity(a, b)` | The cosine of the angle between them. `list_cosine_distance` is 1 minus that | `list_cosine_similarity([1, 0], [1, 1])` | `0.7071067811865475` |
| `list_inner_product(a, b)` | Their inner product. Also `list_dot_product`. `list_negative_inner_product` and `list_negative_dot_product` give it with a minus | `list_inner_product([1, 2], [3, 4])` | `11.0` |

## Structs

| Function | Does | Example | Result |
|---|---|---|---|
| `struct_pack(a := 1, ...)` | A struct with these fields, like `{'a': 1}` | `struct_pack(name := 'Ann', age := 3)` | `{'name': Ann, 'age': 3}` |
| `row(a, b, ...)` | A struct without names, like `(a, b)` | `row(1, 'x')` | `(1, x)` |
| `struct_extract(s, name)` | One field, like `s.name` | `struct_extract({'a': 1, 'b': 2}, 'b')` | `2` |
| `struct_extract_at(s, n)` | The field at this place | `struct_extract_at({'a': 1, 'b': 2}, 1)` | `1` |
| `struct_insert(s, c := 2)` | With more fields | `struct_insert({'a': 1}, b := 2)` | `{'a': 1, 'b': 2}` |
| `struct_update(s, a := 2)` | With fields replaced or added | `struct_update({'a': 1, 'b': 2}, a := 9)` | `{'a': 9, 'b': 2}` |
| `struct_concat(s, t)` | The fields of both | `struct_concat({'a': 1}, {'b': 2})` | `{'a': 1, 'b': 2}` |
| `struct_keys(s)` | The names of its fields | `struct_keys({'a': 1, 'b': 2})` | `[a, b]` |
| `struct_values(s)` | Its values, as a struct without names | `struct_values({'a': 1, 'b': 2})` | `(1, 2)` |
| `struct_contains(s, x)` | Whether a struct without names has this value. Also `struct_has` | `struct_contains(row(4, 7), 7)` | `true` |
| `struct_position(s, x)` | The place of this value in it. Also `struct_indexof` | `struct_position(row(4, 7), 7)` | `2` |

## Maps

| Function | Does | Example | Result |
|---|---|---|---|
| `map(keys, values)` | A map from two lists, like `map {'a': 1}` | `map(['teal', 'smew'], [4, 1])` | `{teal=4, smew=1}` |
| `map_from_entries(l)` | A map from a list of pairs | `map_from_entries([('teal', 4)])` | `{teal=4}` |
| `map_extract_value(m, key)` | The value of a key or NULL, like `m[key]` | `map_extract_value(map {'teal': 4}, 'teal')` | `4` |
| `map_extract(m, key)` | A list with the value, or an empty one. Also `element_at` | `map_extract(map {'teal': 4}, 'smew')` | `[]` |
| `map_keys(m)` `map_values(m)` | All keys, or all values, as a list | `map_keys(map {'teal': 4, 'smew': 1})` | `[teal, smew]` |
| `map_entries(m)` | A list of structs with `key` and `value` | `map_entries(map {'teal': 4})` | `[{'key': teal, 'value': 4}]` |
| `map_concat(m, n)` | The entries of both. Where a key is in both, the last one wins | `map_concat(map {'teal': 4}, map {'teal': 5})` | `{teal=5}` |
| `map_contains(m, key)` | Whether the key is there | `map_contains(map {'teal': 4}, 'smew')` | `false` |
| `map_contains_value(m, value)` | Whether a value is there | `map_contains_value(map {'teal': 4}, 4)` | `true` |
| `map_contains_entry(m, key, value)` | Whether both are there together | `map_contains_entry(map {'teal': 4}, 'teal', 5)` | `false` |
| `cardinality(m)` | How many entries it has | `cardinality(map {'teal': 4, 'smew': 1})` | `2` |

## JSON

The [reference](SQL.md#json) explains paths. Here they are written as `'a'` or `'$.a[0]'`.

| Function | Does | Example | Result |
|---|---|---|---|
| `json_extract(j, path)` | What is there, as JSON, like `->`. Also `json_extract_path` | `json_extract('{"a": [4, 7]}', '$.a[1]')` | `7` |
| `json_extract_string(j, path)` | The same as text, like `->>`. Also `json_extract_path_text` | `json_extract_string('{"a": "teal"}', 'a')` | `teal` |
| `json_value(j, path)` | The same as `json_extract`, but NULL for objects and arrays | `json_value('{"a": [4, 7]}', 'a')` | `NULL` |
| `json_type(j, path)` | What kind of value it is | `json_type('{"a": [4, 7]}', 'a')` | `ARRAY` |
| `json_keys(j, path)` | The names of the fields | `json_keys('{"a": 1, "b": 2}')` | `[a, b]` |
| `json_array_length(j, path)` | How many elements an array has | `json_array_length('[4, 7]')` | `2` |
| `json_exists(j, path)` | Whether the path leads somewhere | `json_exists('{"a": null}', 'a')` | `true` |
| `json_contains(j, part)` | Whether the part is in it | `json_contains('{"a": 1, "b": 2}', '{"b": 2}')` | `true` |
| `json_valid(s)` | Whether a text is JSON | `json_valid('{a}')` | `false` |
| `json_structure(j)` | The types of its fields | `json_structure('{"a": "teal"}')` | `{"a":"VARCHAR"}` |
| `json(s)` | A text as JSON, without spaces | `json('{"a":  1}')` | `{"a":1}` |
| `to_json(x)` | Any value as JSON. Also `json_quote`, `array_to_json` and `row_to_json` | `to_json({'a': [1, 2]})` | `{"a":[1,2]}` |
| `json_object(name, x, ...)` | An object from names and values | `json_object('a', 1, 'b', 'teal')` | `{"a":1,"b":"teal"}` |
| `json_array(a, b, ...)` | An array | `json_array(1, 'teal', null)` | `[1,"teal",null]` |
| `json_merge_patch(j, change)` | Replaces fields, and removes those that are `null` in the change | `json_merge_patch('{"a": 1, "b": 2}', '{"a": null, "b": 3}')` | `{"b":3}` |
| `json_pretty(j)` | With line breaks | `length(json_pretty('{"a": 1}'))` | `14` |
| `from_json(j, types)` | As lists and structs. What does not fit is NULL, or an error with `from_json_strict`. Also `json_transform` and `json_transform_strict` | `from_json('{"a": "7"}', '{"a": "INT"}')` | `{'a': 7}` |

## Aggregates

They make one value from many rows, or from those of each group. The examples use this table:

```sql
create table walks (bird varchar, day date, n int, km double);
insert into walks values ('teal', '2024-03-01', 4, 1.5), ('teal', '2024-03-05', 2, 3.0),
  ('smew', '2024-03-05', 1, 4.5), ('coot', '2024-03-09', 9, 2.0), ('coot', '2024-03-12', null, 5.0);
```

NULLs are left out, except by `count(*)`, `first`, `last`, `list` and those that make JSON. They can have `DISTINCT`, `ORDER BY` and a `FILTER`, as the
[reference](SQL.md#aggregates) shows.

| Function | Does | With `walks` | Result |
|---|---|---|---|
| `count(*)` | How many rows there are | `count(*)` | `5` |
| `count(x)` | How many are not NULL | `count(n)` | `4` |
| `count_if(condition)` | How many rows it is true for. Also `countif` | `count_if(km > 2)` | `3` |
| `sum(x)` | The total | `sum(n)` | `16` |
| `avg(x)` | The mean. Also `mean`. `favg` is more exact for DOUBLE | `avg(n)` | `4.0` |
| `min(x)` `max(x)` | The smallest or largest, of any type | `max(bird)` | `teal` |
| `median(x)` | The value in the middle | `median(n)` | `3.0` |
| `mode(x)` | The value that occurs most often | `mode(day)` | `2024-03-05` |
| `quantile_cont(x, q)` | The value that a share `q` is below, between two if need be | `quantile_cont(km, 0.9)` | `4.8` |
| `quantile_disc(x, q)` | The same, but always a value that is there. Also `quantile` | `quantile_disc(km, 0.9)` | `5.0` |
| `approx_quantile(x, q)` | A value near it. DuckDB estimates it, and here it is exact | `approx_quantile(km, 0.5)` | `3.0` |
| `product(x)` | All multiplied | `product(n)` | `72.0` |
| `fsum(x)` | A sum of DOUBLEs with a smaller error. Also `kahan_sum` and `sumkahan` | `fsum(km)` | `16.0` |
| `geomean(x)` | The geometric mean. Also `geometric_mean` | `round(geomean(km), 4)` | `2.8926` |
| `first(x)` `last(x)` | From the first or last row. Also `arbitrary` for the first | `first(bird order by day)` | `teal` |
| `any_value(x)` | The first that is not NULL | `any_value(n order by day desc)` | `9` |
| `arg_max(x, by)` | `x` from the row where `by` is largest. Also `argmax` and `max_by` | `arg_max(bird, n)` | `coot` |
| `arg_min(x, by)` | And where it is smallest. Also `argmin` and `min_by` | `arg_min(bird, n)` | `smew` |
| `string_agg(s, by)` | All texts in a row, with something in between. Also `group_concat` and `listagg` | `string_agg(distinct bird, ', ' order by bird)` | `coot, smew, teal` |
| `list(x)` | All values as a list. Also `array_agg` | `list(n order by day)` | `[4, 2, 1, 9, NULL]` |
| `json_group_array(x)` | All values as a JSON array | `json_group_array(n order by day)` | `[4,2,1,9,null]` |
| `json_group_object(name, x)` | A JSON object with a field for each row | `json_group_object(km, bird order by day)` | `{"1.5":"teal","3.0":"teal","4.5":"smew","2.0":"coot","5.0":"coot"}` |
| `bool_and(b)` `bool_or(b)` | Whether it is true for all rows, or for one at least | `bool_or(n > 5)` | `true` |
| `bit_and(x)` `bit_or(x)` `bit_xor(x)` | The bits of all values together | `bit_or(n)` | `15` |
| `approx_count_distinct(x)` | About how many different values there are, with little memory | `approx_count_distinct(bird)` | `3` |
| `stddev(x)` | The standard deviation of a sample. Also `stddev_samp`. `stddev_pop` is that of everything | `round(stddev(km), 4)` | `1.5248` |
| `variance(x)` | The variance of a sample. Also `var_samp`. `var_pop` is that of everything | `round(variance(km), 4)` | `2.325` |
| `sem(x)` | The standard error of the mean | `round(sem(km), 4)` | `0.6099` |
| `mad(x)` | The median distance from the median | `mad(km)` | `1.5` |
| `skewness(x)` | How lopsided the values are | `round(skewness(km), 4)` | `0.1622` |
| `kurtosis(x)` | How heavy their tails are. `kurtosis_pop` is that of everything | `round(kurtosis(km), 4)` | `-2.5009` |
| `entropy(x)` | The entropy of how often the values occur, in bits | `round(entropy(bird), 4)` | `1.5219` |
| `corr(y, x)` | The correlation of two columns | `round(corr(n, km), 4)` | `-0.6726` |
| `covar_samp(y, x)` `covar_pop(y, x)` | Their covariance, of a sample or of everything | `round(covar_samp(n, km), 4)` | `-3.1667` |
| `regr_slope(y, x)` `regr_intercept(y, x)` | The line that fits best | `round(regr_slope(n, km), 4)` | `-1.8095` |
| `regr_r2(y, x)` | How well it fits, from 0 to 1 | `round(regr_r2(n, km), 4)` | `0.4524` |
| `regr_count(y, x)` `regr_avgx(y, x)` `regr_avgy(y, x)` `regr_sxx(y, x)` `regr_syy(y, x)` `regr_sxy(y, x)` | How many pairs there are, their means, and the sums of squares behind the line | `regr_count(n, km)` | `4` |

## Window functions

They look at other rows than their own, and need an [`OVER`](SQL.md#window-functions). Aggregates can have one too.

| Function | Gives |
|---|---|
| `row_number()` | The number of the row in its partition |
| `rank()` | The same, but equal rows share a number, and the next one skips as many |
| `dense_rank()` | The same without skipping any |
| `percent_rank()` | The rank from 0 to 1 |
| `cume_dist()` | The share of rows up to this one |
| `ntile(n)` | In which of `n` equal parts the row is |
| `lag(x, n, otherwise)` `lead(x, n, otherwise)` | `x` from `n` rows before or after, 1 if nothing is said |
| `first_value(x)` `last_value(x)` `nth_value(x, n)` | `x` from the first, last or `n`th row of the frame |

```sql
select bird, day, n, row_number() over w as place, lag(n) over w as before, sum(n) over w as so_far
from walks window w as (partition by bird order by day) order by bird, day;
```

```text
┌─────────┬────────────┬────────┬────────┬────────┬────────┐
│ bird    │ day        │ n      │ place  │ before │ so_far │
│ varchar │ date       │ bigint │ bigint │ bigint │ bigint │
├─────────┼────────────┼────────┼────────┼────────┼────────┤
│ coot    │ 2024-03-09 │      9 │      1 │   NULL │      9 │
│ coot    │ 2024-03-12 │   NULL │      2 │      9 │      9 │
│ smew    │ 2024-03-05 │      1 │      1 │   NULL │      1 │
│ teal    │ 2024-03-01 │      4 │      1 │   NULL │      4 │
│ teal    │ 2024-03-05 │      2 │      2 │      4 │      6 │
└─────────┴────────────┴────────┴────────┴────────┴────────┘
5 rows
```

## NULL, choice and the rest

| Function | Does | Example | Result |
|---|---|---|---|
| `coalesce(a, b, ...)` | The first that is not NULL. Also `ifnull` | `coalesce(null, 7)` | `7` |
| `nullif(a, b)` | NULL if they are equal, otherwise `a` | `nullif(7, 7)` | `NULL` |
| `if(condition, a, b)` | `a` or `b`. `CASE WHEN` does it for more than two | `if(3 > 2, 'more', 'less')` | `more` |
| `typeof(x)` | The name of its type | `typeof(1.5)` | `DECIMAL(2,1)` |
| `current_setting(name)` | A setting: `'timezone'`, `'memory_limit'` or `'temp_directory'` | `current_setting('temp_directory') is null` | `false` |
| `nextval(s)` `currval(s)` `lastval()` `setval(s, n)` | Numbers of a [sequence](SQL.md#numbers-that-count-up) | | |
| `unnest(l)` | A row for each element, or a column for each field. See [lists](SQL.md#lists) | | |
| `version()` `current_database()` `current_schema()` | Where a query runs. See [looking around](SQL.md#looking-around) | `current_schema()` | `main` |
