# データソース設定メモ

## 分析対象店舗

- **店舗名**: キング3久山店（キング久山） / 1700
- **運営**: 日新観光株式会社
- **所在地**: 福岡県糟屋郡久山町
- **規模**: スロット 約753台（福岡最大級）→ ハイエナ分析のサンプル数が豊富

## データ公開ページ（候補）

| ソース | URL | 備考 |
|---|---|---|
| キング公式「台情報データ」 | https://nisshin-kanko.co.jp/jackpot/ | 前日・当日＋過去3日。**本命** |
| p-ken.jp | https://p-ken.jp/p-kinghisayama/top/ | 機種・店舗情報 |
| DMMぱちタウン | https://p-town.dmm.com/shops/fukuoka/10757 | アプリで台データ表示 |

> ⚠️ 未確認: 公式ページが「当たり間ハマりG数（スランプ / 大当り履歴）」まで
> 出しているか要検証。ログイン/アプリ必須なら別ソースへ切替。
> 実装前に **robots.txt と利用規約** を必ず確認する。

## この環境（Claude Code on the web）でライブ取得するための設定

現在の環境は **Trusted**（パッケージレジストリと GitHub のみ許可）なので、
ホールサイトへの外部アクセスが egress プロキシでブロックされる。

### 手順（アカウント所有者＝ユーザーが claude.ai 上で実施）

1. [claude.ai/code](https://claude.ai/code) を開く
2. メッセージ欄の上の**クラウド（環境名）アイコン**を選択 → 対象環境の**歯車**（設定）
3. **Network access** を **Custom** に変更
4. **Allowed domains** に対象ドメインを1行ずつ追加:
   ```
   nisshin-kanko.co.jp
   *.nisshin-kanko.co.jp
   ```
   （p-ken.jp / DMM も使うなら `p-ken.jp` / `p-town.dmm.com` も追加）
5. **「Also include default list of common package managers」にチェック**
   （pip 等のインストールを維持するため）
6. 保存

### 重要な注意

- ネットワークポリシーは**セッション開始時に確定**する。設定変更は
  **変更後に開始した新しいセッション**から有効。→ 設定後に**新規セッション**を立てる。
- これは**ユーザー本人が UI で行う設定**。セッション内（Claude 側）からは変更できない。

## 代替パス（ネットワーク設定なしで実装を進める）

対象ページを**ブラウザで開いて「ページのソースを保存」した HTML** を貼ってもらえれば、
egress 制約に関係なく、その実 HTML に合わせた正確なパーサーを実装できる。
`tests/fixtures/` に置いて `scrapers/king_hisayama.py` を作る流れ。
