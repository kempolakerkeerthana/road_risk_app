-- ============ Road Safety app: database demo for sir (MySQL) ============
-- Run these one by one in MySQL Workbench (or the mysql command line).

USE roadsafety;          -- on TiDB Cloud use:  USE test;

-- 1) Show all 12 tables
SHOW TABLES;

-- 2) Show the structure of a table
DESCRIBE locations;
DESCRIBE incidents;

-- 3) Rows in every table (sample data is created automatically)
SELECT 'locations' AS tbl, COUNT(*) AS rows_count FROM locations
UNION ALL SELECT 'junctions', COUNT(*) FROM junctions
UNION ALL SELECT 'traffic_records', COUNT(*) FROM traffic_records
UNION ALL SELECT 'weather_rules', COUNT(*) FROM weather_rules
UNION ALL SELECT 'route_options', COUNT(*) FROM route_options
UNION ALL SELECT 'police_stations', COUNT(*) FROM police_stations
UNION ALL SELECT 'drivers', COUNT(*) FROM drivers
UNION ALL SELECT 'incidents', COUNT(*) FROM incidents
UNION ALL SELECT 'driver_messages', COUNT(*) FROM driver_messages
UNION ALL SELECT 'alerts', COUNT(*) FROM alerts
UNION ALL SELECT 'claims', COUNT(*) FROM claims
UNION ALL SELECT 'predictions', COUNT(*) FROM predictions;

-- 4) Simple look at the data
SELECT * FROM locations;
SELECT * FROM drivers;

-- 5) JOIN of 3 tables: traffic at a junction (traffic_records + junctions + locations)
SELECT l.area, j.name AS junction, t.day_type, t.`hour`, t.avg_delay_min
FROM traffic_records t
JOIN junctions j ON j.id = t.junction_id
JOIN locations l ON l.id = j.location_id
WHERE l.area = 'Madhapur' AND t.day_type = 'Weekday' AND t.`hour` BETWEEN 8 AND 10
ORDER BY j.name, t.`hour`;

-- 6) JOIN of 3 tables: route advice (route_options + locations + weather_rules)
SELECT l.area, r.route_name, r.extra_minutes, r.waterlogging_prone, w.weather,
       CASE WHEN w.avoid_prone = 1 AND r.waterlogging_prone = 1 THEN 'Avoid' ELSE 'OK' END AS status
FROM route_options r
JOIN locations l ON l.id = r.location_id
JOIN weather_rules w ON 1 = 1
WHERE l.area = 'Madhapur' AND w.weather = 'Heavy Rain';

-- 7) JOIN of 4 tables: alerts for a police station (alerts + junctions + locations + police_stations)
SELECT a.id, j.name AS junction, l.area, s.name AS station, a.priority, a.message, a.status, a.created
FROM alerts a
JOIN junctions j ON j.id = a.junction_id
JOIN locations l ON l.id = j.location_id
JOIN police_stations s ON s.id = a.station_id
ORDER BY a.id DESC;

-- 8) JOIN of 5 tables: driver inbox (messages + incidents + junctions + locations + drivers)
SELECT d.name AS driver, m.`text`, m.status, i.kind, j.name AS junction, l.area, m.created
FROM driver_messages m
JOIN drivers d ON d.id = m.driver_id
JOIN incidents i ON i.id = m.incident_id
JOIN junctions j ON j.id = i.junction_id
JOIN locations l ON l.id = j.location_id
ORDER BY m.id DESC;

-- 9) Active road alerts (construction / accident / road damage)
SELECT i.id, i.kind, i.description, j.name AS junction, l.area, i.status, i.created
FROM incidents i
JOIN junctions j ON j.id = i.junction_id
JOIN locations l ON l.id = j.location_id
WHERE i.status = 'Active';

-- 10) Saved predictions with the area (LEFT JOIN: area can be empty)
SELECT p.id, l.area, p.severity, p.confidence, p.note, p.created
FROM predictions p
LEFT JOIN locations l ON l.id = p.location_id
ORDER BY p.id DESC;

-- 11) Dashboard numbers: predictions per severity
SELECT severity, COUNT(*) AS total FROM predictions GROUP BY severity ORDER BY severity;

-- 12) Busiest hour at each junction on weekdays
SELECT j.name AS junction, t.`hour`, t.avg_delay_min
FROM traffic_records t
JOIN junctions j ON j.id = t.junction_id
WHERE t.day_type = 'Weekday'
  AND t.avg_delay_min = (SELECT MAX(t2.avg_delay_min) FROM traffic_records t2
                         WHERE t2.junction_id = t.junction_id AND t2.day_type = 'Weekday')
ORDER BY t.avg_delay_min DESC;
