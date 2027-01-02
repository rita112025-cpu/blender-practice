# Blender 練習專案

## 使用規則（必須遵守，優先於 skill 內的說明）

1. **只用虛構的練習檔。** 不開啟、不複製、不匯入真實專案或工作用的檔案。
2. **每次另存新檔，不覆寫原始 `.blend`。**
   - `--save` 不可與 `--blend` 是同一個檔案。
   - `--save`、`--out` 都要明確指定新檔名，例如 `crate_v002.blend`。
   - 執行前先確認目標檔案不存在；已存在就換檔名，不可覆寫。
   - `review_shots` 會另外產生 `<檔名>_<視角>.png`，`export_asset --batch` 會依物件名稱產生多個檔案，這些也要先確認不存在。
3. **不連接正在開啟的 Blender。** 不使用 MCP、bridge 或任何即時連線，即使 `blender-core` 的說明建議這麼做。一律透過 `run_in_blender.py` 另開背景程序。

## 執行方式

skill 文件中的 `skills/...` 路徑，在本專案要改成 `.claude/skills/...`：

```powershell
python .claude/skills/blender-core/scripts/run_in_blender.py --list
```

## 已安裝的 skill

來源：https://github.com/EL4CTEO/blender-skills ，2.1.4 版，commit `b41afe28b202d88502666979493aaf093e3fccef`，MIT 授權。

- `blender-core`
- `blender-hardsurface-modeling`
- `blender-export-pipelines`
- `blender-asset-qa`

來源：https://github.com/arjun988/blender-skills ，2.2.0 版，commit `7867ac6d76b274f6b7fce65d53d996e4aed3ef2c`，MIT 授權（各資料夾內的 `LICENSE`）。

- `materials`
- `uv-workflow`
- `lighting`

這 3 個的 `SKILL.md` 已修改：原本的 MCP 段落改成用 `run_in_blender.py` 背景執行。更新時不可直接覆蓋，要重新套用這項修改。

skill 文件提到的其他 skill（包括其他 `blender-*`）都沒有安裝。未經使用者同意，不安裝也不更新。
