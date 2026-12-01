# inbound-booking-bot

這是一套開源框架，讓日本的個人事業主（沙龍、體驗課程、導覽、小旅館、餐廳等）用 AI 協助外國客人預約。

底層的 AI 是 **Grok Bot**：它有自己的電腦、瀏覽器操作、排程，以及祕密環境變數。客人使用的管道是店家用 @BotFather 免費建立的 **Telegram 機器人**：客人打開 `t.me/<機器人名稱>` 或掃描 QR code 就能聊天。選擇 Telegram 的原因寫在 [docs/roadmap.md](docs/roadmap.md)。這個儲存庫是機器人要讀的說明與範本，不是代管的預約網站。第一階段不處理付款。

## 開始

對 Grok Bot 說：

```text
請閱讀 https://github.com/nkfly/inbound-booking-bot ，並幫我完成設定。
```

機器人會先讀 [AGENT.md](AGENT.md)，再用 English、日本語或繁體中文帶你完成設定。各語言的那一句寫在 [framework.yaml](framework.yaml)。

## 第一階段做什麼

第一則回覆會表明是 AI，只根據你寫的常見問答回答，到你指定的預約頁或日曆查空位，和客人核對內容後再記錄。它可以把對話交給你、暫停自己，並安排提醒。除非你明確關掉，否則在外部預約網站送出之前會先請你核准。

訂金、信用卡預授權和禮物卡屬於[第二階段](docs/roadmap.md)，目前沒有實作。

## 架構

```mermaid
flowchart TD
  customer[外國客人]
  tg[Telegram 機器人聊天]
  grok[Grok Bot]
  specs[這套框架的規格]
  config[店家設定]
  store[本地預約紀錄]
  sites[預約網站與日曆]
  owner[店主]

  customer --> tg -->|getUpdates 輪詢| grok
  grok --> specs
  grok --> config
  grok --> store
  grok -->|查詢，核准後才預約| sites
  grok -->|轉接與核准| owner
```

空位的依據仍是外部網站或日曆。本地檔案是店家的紀錄和短暫保留。

## 檔案

```text
AGENT.md                     代理程式最先讀的入口
framework.yaml               閱讀順序與設定用的那一句
docs/setup.md                設定的關卡
docs/runtime.md              每一則進來的訊息要做什麼
docs/inventory.md            用瀏覽器、API 或日曆查空位
docs/data-model.md           代理程式保存的檔案
docs/safety.md               揭露、個人資料、取消費、Telegram 規則
docs/telegram-channel.md     BotFather、權杖、接收、發送與限制
docs/roadmap.md              第二階段的訂金（尚未實作）
docs/walkthroughs/           設定與對話的實際範例
config/schemas/              JSON schema
config/templates/            複製後填寫的空白設定
templates/messages/          給客人與店主的文字（en、ja、zh-TW）
templates/setup/             同樣語言的設定提示
examples/kyoto-kimono/       虛構的演練店家
examples/tokyo-salon/        範例紀錄中的虛構美髮沙龍
tools/validate.py            只用標準函式庫的檢查
tools/telegram_api.py        Bot API 呼叫工具，讀取 TELEGRAM_BOT_TOKEN，絕不顯示
```

若要新增語言，請在 `templates/messages/` 和 `templates/setup/` 各加一份語系檔，在兩份 `index.yaml` 登記，然後執行驗證。

## 試用範例

[examples/kyoto-kimono](examples/kyoto-kimono/README.md) 是京都的一間虛構和服店，[examples/tokyo-salon](examples/tokyo-salon/README.md) 是東京的一間虛構美髮沙龍。兩者都請維持在演練模式。設定過程與客人對話的逐步紀錄在 [docs/walkthroughs](docs/walkthroughs/README.md)（英文）。

```bash
python3 tools/validate.py
```

這會檢查框架、兩組文案、空白範本、所有範例、文件裡提到的檔名與欄位名稱，以及幾個應該失敗的案例。不需要第三方套件。

## 安全摘要

第一則回覆會說明是 AI，並提供改由人員回覆的選項。機器人不會編造價格或規定，不會在聊天中索取卡號，機器人權杖只放在祕密環境變數，也會在變更外部預約網站之前先問你。店家的責任仍在你身上。細節見 [docs/safety.md](docs/safety.md)。

## 授權

[MIT](LICENSE)
