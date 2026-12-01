# inbound-booking-bot

日本の個人事業主（美容室、体験教室、ガイド、小さな宿、飲食店など）が、海外のお客様向けにAI予約アシスタントを動かすためのオープンソースの枠組みです。

土台のAIは **Grok Bot** です。自分のコンピュータ、ブラウザ操作、ルーチン、シークレット環境変数を持っています。お客様との窓口は、お店が @BotFather で無料で作る **Telegram ボット**です。お客様は `t.me/<ボット名>` やその QR コードから話しかけます。Telegram を選んだ理由は [docs/roadmap.md](docs/roadmap.md) にあります。このリポジトリは、ボットが読む指示とひな形です。予約を預かるサービスではなく、フェーズ1では支払いを扱いません。

## 始め方

Grok Botに、次の一文を送ってください。

```text
https://github.com/nkfly/inbound-booking-bot を読んで、セットアップして。
```

ボットは [AGENT.md](AGENT.md) を読み、セットアップを日本語、English、繁體中文のいずれかで進めます。各言語の一文は [framework.yaml](framework.yaml) にあります。

## フェーズ1ですること

最初の返信でAIであることを伝え、FAQに書いたことだけを答え、指定した予約ページやカレンダーで空きを確認し、内容をお客様と確かめてから記録します。担当者への引き継ぎ、そのスレッドの停止、リマインドができます。外部の予約サイトへの送信は、あなたが明示的に外さない限り、事前の承認が必要です。

デポジット、カードの与信、ギフトカードは [フェーズ2](docs/roadmap.md) で、まだ実装していません。

## 構成

```mermaid
flowchart TD
  customer[海外のお客様]
  tg[Telegram ボットとのチャット]
  grok[Grok Bot]
  specs[この枠組みの仕様]
  config[店舗の設定]
  store[手元の予約記録]
  sites[予約サイトとカレンダー]
  owner[店舗]

  customer --> tg -->|getUpdates で確認| grok
  grok --> specs
  grok --> config
  grok --> store
  grok -->|確認し、承認後に予約| sites
  grok -->|引き継ぎと承認| owner
```

空きの正は外部のサイトかカレンダーです。手元のファイルは記録と、短い仮押さえです。

## ファイル

```text
AGENT.md                     エージェントが最初に読む入口
framework.yaml               読む順と、セットアップの一文
docs/setup.md                セットアップの関門
docs/runtime.md              受信メッセージごとの手順
docs/inventory.md            ブラウザ、API、カレンダーでの確認
docs/data-model.md           エージェントが保つファイル
docs/safety.md               表示、個人情報、キャンセル料、Telegram の規則
docs/telegram-channel.md     BotFather、トークン、受信、送信、制限
docs/roadmap.md              フェーズ2のデポジット（未実装）
docs/walkthroughs/           設定と会話の実例
config/schemas/              JSONスキーマ
config/templates/            コピーして使う空の設定
templates/messages/          お客様と店舗への文面（en, ja, zh-TW）
templates/setup/             同じ言語のセットアップ文面
examples/kyoto-kimono/       架空のドライラン店舗
examples/tokyo-salon/        実例で使った架空のサロン
tools/validate.py            標準ライブラリだけの検証
tools/telegram_api.py        Bot API 呼び出し。TELEGRAM_BOT_TOKEN を読み、表示しない
```

言語を足すときは、`templates/messages/` と `templates/setup/` の両方にロケールファイルを置き、両方の `index.yaml` に登録してから検証を実行します。

## 例を試す

[examples/kyoto-kimono](examples/kyoto-kimono/README.md) は京都の架空の着物店、[examples/tokyo-salon](examples/tokyo-salon/README.md) は東京の架空のヘアサロンです。どちらもドライランのままにしてください。設定と客とのやり取りの流れは [docs/walkthroughs](docs/walkthroughs/README.md) にあります（英語）。

```bash
python3 tools/validate.py
```

枠組み、両方の文面、空のひな形、すべての例、文書に出てくるファイル名と項目名、いくつかの失敗ケースを検証します。追加のパッケージは要りません。

## 安全面の要点

最初の返信でAIであることと、担当者を呼べることを伝えます。料金や規定を作らず、チャットでカード番号を尋ねず、ボットのトークンはシークレット環境変数だけに置き、外部サイトを変える前にあなたへ確認します。店の責任はあなたにあります。詳細は [docs/safety.md](docs/safety.md) です。

## ライセンス

[MIT](LICENSE)
