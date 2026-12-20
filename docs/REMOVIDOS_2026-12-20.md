# Arquivos removidos na arrumação de 20/12/2026

Nada daqui era usado pelo app da nuvem (`gabinete_dota_app.py`) nem pelos robôs
(conferido seguindo os imports a partir do app e dos workflows). O preço não mudou:
Team Spirit x Team Liquid MD3 deu 33,1% por mapa e 25,7% na série antes e depois.
O atalho `SETUP_AND_RUN_GABINETE_DOTA_WINDOWS.bat` agora abre o app atual.

Para recuperar qualquer um:

```
git checkout 1771974 -- caminho/do/arquivo
```

## Pasta backups/ inteira (630 arquivos)

Cópias de agosto (`backups/pre_separacao_20260815_190640/`), antes da separação LoL/Dota.

## Apps antigos, peças sem uso e testes delas

- GabineteDotaFINAL.py
- GabineteDotaFINAL_legacy_tk.py
- app_core/app_settings_config_core.py
- app_core/artifact_loaders_core.py
- app_core/csv_gate_core.py
- app_core/diagnostics_helpers_core.py
- app_core/feature_flags_ui_core.py
- app_core/fit_quality_report_core.py
- app_core/governance_report_core.py
- app_core/governance_runtime_core.py
- app_core/identity_registry_audit_core.py
- app_core/lines_stage_ui_core.py
- app_core/live_player_props_runtime_core.py
- app_core/market_v2_panel_ui_core.py
- app_core/market_window_analysis_core.py
- app_core/ml_adjust_helpers_core.py
- app_core/ml_league_pricing_runtime_core.py
- app_core/ml_monitoring_core.py
- app_core/nav_pages_core.py
- app_core/picks_import_core.py
- app_core/prediction_health_core.py
- app_core/pricing_distortion_audit_core.py
- app_core/quick_maintenance_ui_core.py
- app_core/resumo_calibration_core.py
- app_core/resumo_presets_core.py
- app_core/runtime_canary_core.py
- app_core/runtime_wrappers_core.py
- app_core/technical_calibration_ui_core.py
- app_core/technical_fit_calibration_ui_core.py
- app_core/ui_stale_state_core.py
- audit_fase1a.py
- dota_app.py
- eval_fadiga.py
- eval_fadiga_gate.py
- eval_nota_momentum.py
- eval_objetivos_e_janelas.py
- eval_whr_anocego.py
- gate_calibradores_dota.py
- medir_sinal_players.py
- mlcore/fit_series_bo_core.py
- mlcore/online_tracking.py
- mlcore/selfcheck.py
- mlcore/selfcheck_lines.py
- mlcore/selfcheck_stats.py
- mlcore/temporada.py
- mlcore/tests/test_app_settings_config_core.py
- mlcore/tests/test_csv_gate_core.py
- mlcore/tests/test_feature_flags_ui_core.py
- mlcore/tests/test_fit_quality_report_core.py
- mlcore/tests/test_fit_series_bo_core.py
- mlcore/tests/test_governance_report_core.py
- mlcore/tests/test_governance_runtime_core.py
- mlcore/tests/test_identity_registry_audit_core.py
- mlcore/tests/test_market_v2.py
- mlcore/tests/test_ml_monitoring_core.py
- mlcore/tests/test_online_tracking.py
- mlcore/tests/test_picks_import_core.py
- mlcore/tests/test_prediction_health_and_fit_quality.py
- mlcore/tests/test_prediction_health_core.py
- mlcore/tests/test_pricing_distortion_audit_core.py
- mlcore/tests/test_quick_maintenance_ui_core.py
- mlcore/tests/test_resumo_presets_calibration.py
- mlcore/tests/test_runtime_canary_core.py
- mlcore/tests/test_selfcheck_helpers.py
- mlcore/tests/test_technical_calibration_ui_core.py
- mlcore/tests/test_technical_fit_calibration_ui_core.py
- mlcore/tests/test_temporada.py
- mlcore/tests/test_ui_stale_state.py
- tools/afinar_temp_nota_dota.py
- tools/envelhecimento_dota.py
