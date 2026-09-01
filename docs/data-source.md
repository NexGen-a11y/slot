# データソース設定メモ

## 分析対象店舗

- **店舗名**: キング3久山店（キング久山） / 1700
- **運営**: 日新観光株式会社
- **所在地**: 福岡県糟屋郡久山町
- **規模**: スロット 約753台（福岡最大級）→ ハイエナ分析のサンプル数が豊富

## データ公開ページ（2026-09-01 に実サイトで確認済み）

公式入口ページ https://nisshin-kanko.co.jp/jackpot/ は**マーケ用の案内**で、
実データ本体は持たない。ページ内から店舗ごとの **P'sCUBE（P-town/DMM データ）**
ページへリンクしている。入口 HTML の `img alt` で店舗と URL の対応を確認した:

| 店舗 | データURL（P'sCUBE） |
|---|---|
| **キング3久山店1700（本命）** | https://www.pscube.jp/dedamajyoho-P-townDMMpachi/**c764902**/ |
| キング2 | https://www.pscube.jp/dedamajyoho-P-townDMMpachi/c764901/ |
| 那珂川キング本店1500 | https://www.pscube.jp/dedamajyoho-P-townDMMpachi/c764903/ |

> ⚠️ c 番号はメンテ等で変わり得るため、スクレイパーは入口ページを取得して
> 「久山」を含むリンクを**動的に解決**する（`king_hisayama.py`）。
> 上表はフォールバック用の実測値。

### ライブ取得の状況（実測）

| ドメイン | この環境からの到達性 |
|---|---|
| `nisshin-kanko.co.jp` | ✅ 200。入口ページ・URL 解決に使用（実データで確認済み） |
| `www.pscube.jp`（データ本体） | ⛔ **HTTP 403**。Cloudflare の bot 対策 |
| `p-ken.jp` / `p-town.dmm.com` | ⛔ egress ポリシーで CONNECT 403（未許可ドメイン） |

- **pscube の 403 は IP レピュテーション由来**。robots.txt は静的配信され 200 だが、
  データページ（`/dedamajyoho-P-townDMMpachi/cXXXXXX/`）は
  「お知らせ / メンテナンス」ページ（`/cdn-cgi/challenge-platform/...`）を返す。
  クラウド/データセンターの egress IP が Cloudflare にブロックされるため。
- egress プロキシ経由の**ヘッドレスブラウザ（Playwright/Chromium）でも回避不可**:
  プロキシは WebSocket リレーで、Chromium の TLS トンネルが数秒で切断される
  （proxy README「WebSocket upgrades は非対応」）。→ ブラウザ・レンダリング経路も不可。
- **pscube の robots.txt**: `User-agent: *` は `Allow: /` だが、`ClaudeBot` は
  `Disallow: /`。content-signal は `ai-train=no, use=reference`。
  取得は個人のハイエナ分析（reference 目的）に限り、robots・レート制限を厳守。

> 結論: 本環境から**キング久山の台データ（大当り履歴）をライブ取得することは、
> Cloudflare の bot 対策を回避せずには不可**。回避は行わない。
> 実データを流すには下記いずれかが必要。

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

## 実データを流す方法（現状の推奨）

Cloudflare にブロックされない環境で pscube のデータページを取得する。

### A. 保存済み HTML をパースする（すぐ試せる・推奨）

正規のブラウザ（住宅回線）で
`https://www.pscube.jp/dedamajyoho-P-townDMMpachi/c764902/` を開き、
「ページのソースを保存」した HTML を渡す。実装済みの同じパーサーで解析できる:

```bash
# 保存した HTML を直接パース
pachislot-scraper collect --hall king_hisayama --html path/to/kinghisayama.html --date 2026-09-01
# もしくは tests/fixtures/king_hisayama_pscube_YYYYMMDD.html に置けば自動で拾う
```

> ⚠️ pscube のデータページ実 DOM は本環境から確認できていないため、
> `king_hisayama.py` の `parse()` のセレクタは**実ページで要確定**。
> 表を特定できない場合は黙って空を返さず `NotImplementedError` で失敗する。
> 実 HTML を 1 枚もらえれば、セレクタを実データに合わせて確定する。

### B. 住宅回線相当の egress を持つ環境でライブ実行

`king_hisayama.py` は入口ページから URL を解決してライブ取得する。
Cloudflare にブロックされない IP（住宅系プロキシ等）から実行すれば、
そのまま `collect` でライブ取得できる。egress 許可ドメインに
`nisshin-kanko.co.jp` と `www.pscube.jp` を含めること。

### 参考: この環境（Claude Code on the web）の egress 設定

ネットワークポリシーは**セッション開始時に確定**する。設定は
claude.ai/code のクラウド環境設定 → Network access → Custom で
`nisshin-kanko.co.jp` / `www.pscube.jp` を許可する（変更後の新規セッションから有効）。
ただし上記のとおり、許可しても pscube 側の Cloudflare でブロックされる。
