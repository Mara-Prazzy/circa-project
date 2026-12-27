-- Reference data for a fresh CIRCA database.
--
-- Loaded by `python scripts/setup_test_db.py --from-schema` after schema.sql.
-- It creates the rows the V2 pipeline and dashboards expect to exist before
-- any time-series data is ingested: device types, the site, the devices and
-- the attribute definitions for Studer, Enphase and Open Weather.
-- (Kaatru attributes and Enphase panels are added by seed_metadata_v2.py.)
--
-- IDs that the code or the views in schema.sql depend on are fixed here:
--   * artefact 1 = Studer, 2 = Enphase gateway, 3 = Open Weather (backfill_data_v2.py)
--   * artefacttype 3 = Kaatru weather station (seed_metadata_v2.py)
--   * Enphase attributes 1, 2, 33, 44 (view v_enphase, used by the Enphase dashboards)
--   * Open Weather attributes 6-31 (view v_open_weather)
--   * grid_input_voltage_l1 = 36 (as in the original database)
-- Other IDs, names, units and the site details are placeholders. Replace this
-- file with the real reference data from the original `circa` database when
-- you have it.

BEGIN;

INSERT INTO public.artefacttype (id, code, name, notes) VALUES
    (1, 'STUDER', 'Studer', 'Studer inverter'),
    (2, 'ENPHASE', 'Enphase', 'Enphase solar gateway (15-min energy)'),
    (3, 'WEATHER_STATION', 'Kaatru', 'Kaatru IoT weather station'),
    (4, 'OPEN_WEATHER', 'Open Weather', 'Open Weather API');

INSERT INTO public.solarsite (id, site_code, site_name, timezone_name) VALUES
    (1, 'FORMULA_HOUSE', 'FormulaHouse', 'UTC');

INSERT INTO public.location (locationid, locationname) VALUES
    (1, 'FormulaHouse');

INSERT INTO public.artefact (id, site_id, artefact_type_id, artefact_code, display_name) VALUES
    (1, 1, 1, 'STUDER_001', 'Studer Inverter - FormulaHouse'),
    (2, 1, 2, 'ENPHASE_001', 'Enphase Gateway - FormulaHouse'),
    (3, 1, 4, 'OPEN_WEATHER_001', 'Open Weather - FormulaHouse');

INSERT INTO public.artefacttypeattribute (id, artefact_type_id, attribute_name, attribute_unit, data_type) VALUES
    (1, 2, 'energy_produced', 'Wh', 'number'),
    (2, 2, 'energy_consumed', 'Wh', 'number'),
    (6, 4, 'timezone', NULL, 'number'),
    (7, 4, 'city_name', NULL, 'text'),
    (8, 4, 'latitude', NULL, 'number'),
    (9, 4, 'longitude', NULL, 'number'),
    (10, 4, 'temperature', 'C', 'number'),
    (11, 4, 'visibility', 'm', 'number'),
    (12, 4, 'dew_point', 'C', 'number'),
    (13, 4, 'feels_like_temperature', 'C', 'number'),
    (14, 4, 'temperature_min', 'C', 'number'),
    (15, 4, 'temperature_max', 'C', 'number'),
    (16, 4, 'pressure', 'hPa', 'number'),
    (17, 4, 'sea_level', 'hPa', 'number'),
    (18, 4, 'ground_level', 'hPa', 'number'),
    (19, 4, 'humidity', '%', 'number'),
    (20, 4, 'wind_speed', 'm/s', 'number'),
    (21, 4, 'wind_degree', 'deg', 'number'),
    (22, 4, 'wind_gust', 'm/s', 'number'),
    (23, 4, 'rain_1h', 'mm', 'number'),
    (24, 4, 'rain_3h', 'mm', 'number'),
    (25, 4, 'snow_1h', 'mm', 'number'),
    (26, 4, 'snow_3h', 'mm', 'number'),
    (27, 4, 'clouds_all', '%', 'number'),
    (28, 4, 'weather_id', NULL, 'number'),
    (29, 4, 'weather_main', NULL, 'text'),
    (30, 4, 'weather_description', NULL, 'text'),
    (31, 4, 'weather_icon', NULL, 'text'),
    (33, 2, 'grid_exported', 'Wh', 'number'),
    (36, 1, 'grid_input_voltage_l1', NULL, 'number'),
    (44, 2, 'grid_imported', 'Wh', 'number'),
    (100, 1, 'battery_voltage_l1', NULL, 'number'),
    (101, 1, 'battery_voltage_l2', NULL, 'number'),
    (102, 1, 'battery_voltage_l3', NULL, 'number'),
    (103, 1, 'grid_input_voltage_l2', NULL, 'number'),
    (104, 1, 'grid_input_voltage_l3', NULL, 'number'),
    (105, 1, 'grid_input_current_l1', NULL, 'number'),
    (106, 1, 'grid_input_current_l2', NULL, 'number'),
    (107, 1, 'grid_input_current_l3', NULL, 'number'),
    (108, 1, 'apparent_power_output_l1', NULL, 'number'),
    (109, 1, 'apparent_power_output_l2', NULL, 'number'),
    (110, 1, 'apparent_power_output_l3', NULL, 'number'),
    (111, 1, 'power_output_w_external_l1', NULL, 'number'),
    (112, 1, 'power_output_w_external_l2', NULL, 'number'),
    (113, 1, 'power_output_w_external_l3', NULL, 'number'),
    (114, 1, 'output_frequency_l1', NULL, 'number'),
    (115, 1, 'output_frequency_l2', NULL, 'number'),
    (116, 1, 'output_frequency_l3', NULL, 'number'),
    (117, 1, 'grid_input_frequency_l1', NULL, 'number'),
    (118, 1, 'grid_input_frequency_l2', NULL, 'number'),
    (119, 1, 'grid_input_frequency_l3', NULL, 'number'),
    (120, 1, 'xt_phase_l1', NULL, 'number'),
    (121, 1, 'xt_phase_l2', NULL, 'number'),
    (122, 1, 'xt_phase_l3', NULL, 'number'),
    (123, 1, 'xt_mode_l1', NULL, 'number'),
    (124, 1, 'xt_mode_l2', NULL, 'number'),
    (125, 1, 'xt_mode_l3', NULL, 'number'),
    (126, 1, 'grid_status_l1', NULL, 'number'),
    (127, 1, 'grid_status_l2', NULL, 'number'),
    (128, 1, 'grid_status_l3', NULL, 'number'),
    (129, 1, 'xt_rme_l1', NULL, 'number'),
    (130, 1, 'xt_rme_l2', NULL, 'number'),
    (131, 1, 'xt_rme_l3', NULL, 'number'),
    (132, 1, 'xt_aux1_l1', NULL, 'number'),
    (133, 1, 'xt_aux1_l2', NULL, 'number'),
    (134, 1, 'xt_aux1_l3', NULL, 'number'),
    (135, 1, 'xt_aux2_l1', NULL, 'number'),
    (136, 1, 'xt_aux2_l2', NULL, 'number'),
    (137, 1, 'xt_aux2_l3', NULL, 'number'),
    (138, 1, 'battery_voltage_l1_1', NULL, 'number'),
    (139, 1, 'battery_voltage_l2_2', NULL, 'number'),
    (140, 1, 'battery_voltage_l3_3', NULL, 'number'),
    (141, 1, 'battery_current_l1', NULL, 'number'),
    (142, 1, 'battery_current_l2', NULL, 'number'),
    (143, 1, 'battery_current_l3', NULL, 'number'),
    (144, 1, 'studer_grid_imp_exp_l1', NULL, 'number'),
    (145, 1, 'studer_grid_imp_exp_l2', NULL, 'number'),
    (146, 1, 'studer_grid_imp_exp_l3', NULL, 'number'),
    (147, 1, 'power_output_l1', NULL, 'number'),
    (148, 1, 'power_output_l2', NULL, 'number'),
    (149, 1, 'power_output_l3', NULL, 'number'),
    (150, 1, 'studer_temperature_l1', NULL, 'number'),
    (151, 1, 'studer_temperature_l2', NULL, 'number'),
    (152, 1, 'studer_temperature_l3', NULL, 'number'),
    (153, 1, 'battery_voltage', NULL, 'number'),
    (154, 1, 'battery_current', NULL, 'number'),
    (155, 1, 'battery_state_of_charge', NULL, 'number'),
    (156, 1, 'battery_temperature', NULL, 'number'),
    (157, 1, 'solar_power', NULL, 'number'),
    (158, 1, 'xt_dbg1', NULL, 'number'),
    (159, 1, 'bsp_loce', NULL, 'number'),
    (160, 1, 'sys_msg', NULL, 'number'),
    (161, 1, 'sys_scom_err', NULL, 'number'),
    (162, 1, 'vt_psom_1', NULL, 'number'),
    (163, 1, 'vt_psom_all', NULL, 'number'),
    (164, 1, 'vt_mode', NULL, 'number'),
    (165, 1, 'vt_tp1m', NULL, 'number'),
    (166, 1, 'vt_upvm', NULL, 'number'),
    (167, 1, 'vt_ibam', NULL, 'number'),
    (168, 1, 'vt_ubam', NULL, 'number'),
    (169, 1, 'vt_phas', NULL, 'number'),
    (170, 1, 'vt_rme', NULL, 'number'),
    (171, 1, 'vt_aux_1', NULL, 'number'),
    (172, 1, 'vt_aux_2', NULL, 'number');

-- Move the id sequences past the fixed IDs so later inserts don't collide.
SELECT setval('public.artefacttype_id_seq', (SELECT MAX(id) FROM public.artefacttype));
SELECT setval('public.solarsite_id_seq', (SELECT MAX(id) FROM public.solarsite));
SELECT setval('public.artefact_id_seq', (SELECT MAX(id) FROM public.artefact));
SELECT setval('public.artefacttypeattribute_id_seq', (SELECT MAX(id) FROM public.artefacttypeattribute));

COMMIT;
