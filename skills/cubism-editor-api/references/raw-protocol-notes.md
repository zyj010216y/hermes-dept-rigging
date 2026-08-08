# Cubism External API — verified session notes (2026-08-05)

All findings below were verified live against Cubism 5.4.00 alpha1 on macOS
(Apple M5), model C17Girl.cmo3 (ModelUID 4876a4c136f9402bb1d6fb9c35949eaf,
DocumentUID ac1e4894b4154587b66557425ef7458f).

## Startup / persistence
- `CExternalAppSettingDialog.RemoteConnect.ser` (java.lang.Boolean) = true → integration
  enabled persists across restarts. `CExternalAppManager.ServerPort.ser` = 22033.
- After `open` launch: port NOT listening at 25s, LISTENING at ~60s. The previous
  session misdiagnosed this as "switch resets to off — re-enable in GUI". It does not.
- Check: `lsof -nP -iTCP:22033 -sTCP:LISTEN` → `CubismEdi ... TCP *:22033 (LISTEN)`.

## Auth
- RegisterPlugin payload `{"Token": "c9af16da...", "Name": "..."}` → response echoes the
  same token. GetIsApproval/GetIsEditApproval → `{"Result": true}` (permissions from a
  previous session survive restarts).
- 6 AppMemoryData entries in `ExternalApp_user.xml`; token.txt matches the last one.

## IsExactMatch matrix (EditRotationDeformer, Id=DefHead, Angle=8)
All within EditBegin(Silent) / EditEnd(Cancel=true) transactions:

| Parameters passed                    | IsExactMatch | Result |
|--------------------------------------|--------------|--------|
| none (Angle only)                    | —            | true   |
| []                                   | default      | true   |
| [{ParamAngleX:30}]                   | default(true)| "No keyform found" |
| [{ParamAngleX:30}]                   | false        | true   |
| [{ParamAngleX:30},{ParamAngleY:30},{ParamAngleZ:30}] | default | true |
| [{ParamAngleX:30},{ParamAngleY:30}]  | default      | "No keyform found" |
| [{ParamAngleX:30}] (int 30)          | default      | "No keyform found" |
| [{ParamAngleX:30}] on DefEyeBallR    | false        | true   |
| [{ParamEyeLOpen:0 or 1}] on DefEyeLidR | false      | "No keyform found" |

Interpretation: keyforms are keyed by the full parameter signature; exact match
requires the complete set; fuzzy match accepts a subset; no keyform for the param at
all (DefEyeLidR/ParamEyeLOpen) fails even fuzzy. No keyform creation exists.

## Persistence proof
- Init: GetObject @ParamAngleX=-30/0/30 → Angle 6.0 / BaseAngle 0.0 everywhere.
- Edit {ParamAngleX:30, Angle:8, IsExactMatch:false} (EditEnd Cancel=false) →
  @30 → Angle 8.0; @-30 and @0 unchanged (6.0).
- Edit {ParamAngleX:-30, Angle:8, fuzzy} → @-30 → 8.0 (30 stayed 8.0, 0 stayed 6.0).
- Restore loop wrote 6.0 back at 30/-30/0 → all 6.0 again.
- Original .cmo3 mtime unchanged by all this (editor saves only on user save);
  auto-backup appeared in ~/Library/Live2D/Cubism5.4alpha_Editor/backup/.

## Response shapes
- GetObject: `{"Data": {"Data": {"Angle":6.0,...,"Position":{"X":..,"Y":..},...},
  "Result": true, "Type": "RotationDeformer"}}` — note the DOUBLE nesting.
- Error: `{"Type":"Error","Method":...,"Data":{"ErrorType":"InvalidParameter",
  "Description":"No keyform found matching the specified parameter key."}}`
- GetCurrentDocumentUID with no doc open: no response until timeout (probe must have a
  timeout). With doc open: `{"DocumentUID":"ac1e48..."}`.
- GetCurrentModelUID with no doc: `{"ErrorType":"InvalidModel","Description":"Model not found."}`
- EditBegin while animation playing: `"ExternalAPI.EditBegin : Unable to begin. JOGL
  animation is started."` (INFO log line; response is an error).

## Misc verified
- SendCubismLog `{"LogLevel":"Info","Message":"ac-probe test log"}` → logged by
  `com.live2d.cubism.doc.webSocket.api.common.y` in log.txt.
- GetAPIVersion → 1.1.0 (request Version "1.1.0"; response Version varies 0.9.x/1.1.0).
- .cmo3 magic bytes: `CAFF 0000 002d 2d2d 2d ...` — proprietary, not zip.
- ChatGPT.app codex app-server spawns one cubism-mcp per MCP consumer (3 concurrent
  instances observed, all sharing the token; editor accepts all).
- The venv python with websockets used for probing:
  `~/.cache/uv/archive-v0/_M0fUqC3PQ26pM_5/bin/python3` (uv ephemeral; path may change —
  locate via `find ~/.cache/uv -maxdepth 5 -type d -name site-packages` + check for
  websockets dir).
