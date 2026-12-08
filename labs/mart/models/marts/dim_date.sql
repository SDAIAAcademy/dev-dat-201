select cast(d as date)                    as date_day,
       strftime(d, '%Y-%m')               as month,
       isodow(d)                          as iso_weekday
from range(date '2026-01-01', date '2026-04-01', interval 1 day) t(d)
