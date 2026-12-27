# 虛構機櫃 3D 展示

用 Blender 建模、three.js 顯示的互動式機櫃。整個展示頁是一個 HTML 檔，不需要網路也能開。

> **這是虛構練習，不是工程交付。** 尺寸、設備名稱、型號與序號全部是編的，請勿當作設計或採購依據。
> 本專案以 AI 工具協助製作。

![前門打開並選取示範主機 B2 的機櫃](files/rack-viewer/review/web_v004/03_select_Device_2U.png)

## 怎麼開啟

下載 [`index.html`](index.html)，用瀏覽器開啟即可。需要支援 WebGL 2 的瀏覽器。

## 怎麼操作

| 想做的事 | 滑鼠或觸控 | 鍵盤（先用 Tab 移到模型） |
|---|---|---|
| 旋轉 | 拖曳 | 方向鍵 |
| 縮放 | 滾輪或兩指 | `+`、`-` |
| 開關門 | 「打開前門」「打開後門」 | Tab 移到按鈕，按 Enter |
| 看前門標籤 | 「看標籤」 | 同上 |
| 回到原本視角 | 「重設視角」 | 同上 |
| 查看設備說明 | 點模型裡的設備，或點設備清單 | Tab 移到清單，按 Enter |

系統設定為減少動態效果時，開門和移動鏡頭會直接到位，不播動畫。

## 目前版本

| 用途 | 檔案 |
|---|---|
| 首頁 | [`index.html`](index.html)，內容與 `rack-viewer_v004.html` 完全相同 |
| 展示頁 | [`files/rack-viewer/rack-viewer_v004.html`](files/rack-viewer/rack-viewer_v004.html) |
| 模型 | [`files/rack-viewer/rack_v003.glb`](files/rack-viewer/rack_v003.glb) |

其他檔名的 `rack-viewer*.html`、`rack-check*.html` 和 `rack*.glb` 是舊版或檢查用的頁面，保留作為紀錄。

## 檔案說明

| 路徑 | 內容 |
|---|---|
| `files/rack-viewer/make_label.py` | 產生前門標籤圖片 |
| `files/rack-viewer/build_rack_v002.py` | 建立機櫃模型 |
| `files/rack-viewer/finalize_rack.py` | 套用修改器並重新展開 UV |
| `files/rack-viewer/check_rack_v002.py` | 檢查模型的尺寸、名稱、門軸與碰撞 |
| `files/rack-viewer/web/v004/` | 目前展示頁的原始碼 |
| `files/rack-viewer/build_page_v004.mjs` | 把網頁、模型和 three.js 打包成一個 HTML |
| `files/rack-viewer/review/` | 模型與網頁的檢查截圖 |
| `scripts/`、`toolbox/` | 另一個練習：虛構工具箱 |
| `.claude/skills/` | 建模時使用的 4 個 Blender skill |

`.blend` 檔會記錄本機路徑，所以沒有上傳，可以用下面的步驟重新產生。

## 怎麼重新產生

需要 Blender 5.3、Python 3.9 以上和 Node.js 20.11 以上。以下指令都在專案根目錄執行。輸出檔名必須是還不存在的檔案；這裡用 `my_` 開頭，避免和現有檔案重複。

只重新打包網頁：

```powershell
npm ci --prefix files/rack-viewer --ignore-scripts
node files/rack-viewer/build_page_v004.mjs files/rack-viewer/rack_v003.glb my_viewer.html
```

從頭產生模型：

```powershell
$run = ".claude/skills/blender-core/scripts/run_in_blender.py"
python $run --empty files/rack-viewer/make_label.py -- --out my_label.png
python $run --empty files/rack-viewer/build_rack_v002.py -- --label my_label.png --save my_rack.blend
python $run --blend my_rack.blend files/rack-viewer/finalize_rack.py -- --save my_rack_final.blend
python $run --blend my_rack_final.blend --tool export_asset -- --preset gltf --no-anim --out my_rack.glb
python $run --empty --require-pass files/rack-viewer/check_rack_v002.py -- --file my_rack.glb
```

重新產生的 `.glb` 形狀和檢查結果相同，但不會與原檔逐位元組相同。

## 測試範圍

已在 Windows 的 Chrome 測過桌面尺寸、模擬的 390 px 手機寬度、鍵盤操作、斷網開啟，以及減少動態效果。

**沒有測過真實手機、Safari 和 Firefox。**

## 授權

- 本專案的腳本、模型、網頁和圖片：[MIT](LICENSE)，© 2026 rita112025-cpu。
- `.claude/skills/` 裡的 4 個 Blender skill：屬於 EL4CTEO，來自 [blender-skills](https://github.com/EL4CTEO/blender-skills)，[MIT](.claude/skills/LICENSE)。
- 打包在展示頁裡的 [three.js](https://github.com/mrdoob/three.js)：MIT，屬於 three.js 作者群。
