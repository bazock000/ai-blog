# ai-blog

無料のAIだけでブログ記事を作る仕組み。企画から執筆、はてなブログの下書き登録までを12工程のワークフローで回す。公開は人間だけが行う。

- ブログ: [arakisigerunews.hateblo.jp](https://arakisigerunews.hateblo.jp/)（はてなID: arakisigeru、ブログ名「荒木茂今日のニュース」）
- 設計図: 「AIブログ制作システム 全体設計図 Ver.1.2」（2026-12-02）
- 状態（2026-12-02）: 試作記事1本目が完成（STEP 11 終了）。決定稿の下書きは[こちら](https://arakisigerunews.hateblo.jp/entry/2026/12/02/204243)。あとは STEP 12（公開）のみで、みつさんが行う。ブログの立ち上げ自体はまだ未決定。

## 12工程のワークフロー

| STEP | 工程 | 担当 | 実行場所 | 成果物 |
| --- | --- | --- | --- | --- |
| 1 | テーマ決定 | 人間 | チャット / パネル | テーマ（方向性だけでも可） |
| 2 | リサーチ（材料集め） | 銀次 | チャット | last30daysのブリーフ |
| 3 | 企画書作成 | 銀次 | リポジトリ | `plans/<slug>.md` |
| 4 | 企画承認 | 人間 | チャット | 承認（`status: approved`） |
| 5 | 執筆 | OpenCode | GitHub Actions | `drafts/<slug>.md` |
| 6 | 編集 | OpenCode | GitHub Actions | `drafts/<slug>-edited.md` |
| 7 | ファクトチェック | OpenCode | GitHub Actions | `factcheck/<slug>.md` |
| 8 | SEO | OpenCode | GitHub Actions | `seo/<slug>.json` |
| 9 | アイキャッチ制作 | 銀次 | Canva | `assets/<slug>/eyecatch.png` |
| 10 | 下書き登録 | 銀次 | GitHub Actions | はてなブログの下書き |
| 11 | 最終確認 | 人間 | はてな下書きプレビュー | 修正指示（チャットで） |
| 12 | 公開 | 人間 | はてなブログ | 公開記事 |

- フェーズ: 企画（1–4）／執筆パイプライン（5–8）／仕上げと登録（9–10）／公開判断（11–12）。
- 各工程は失敗したらその場で止まる。次の工程には進まない。失敗時は実行ページURLつきで報告する。
- ファクトチェックで裏付け不足が出たら、記事を直すのではなく「指摘リスト」として人間（STEP 11）に渡す。
- 重たい処理は GitHub Actions に逃がし、銀次のトークン消費を抑える。

## 決まっていること

### 料金・モデル（$0、上限なしの課金なし）

- 上限 **$0、無料のみ**。課金への自動切替はしない。
- fallback: DeepSeek V4.1 Flash Free（OpenCode Zen、`opencode/deepseek-v4.1-flash-free`）→ Gemini 3.5-flash-lite（無料枠）→ どちらも使えなければ止めて実行ページURLつきで報告する。
- DeepSeek V4.1 Flash Free は「期間限定、終了日なし」。有料の DeepSeek V4.1 Flash（Zenで $0.30 / $1.20 per 1M tokens）への切替はしない。
- OpenCode の認証は Secrets の `OPENCODE_API_KEY`（Zenのキー）。キーは Models: Request 権限つきで作ること。Read-only のキーはモデルを呼べず「This API key can't call models」で失敗する。
- 執筆〜SEOは `opencode run --auto -m opencode/deepseek-v4.1-flash-free` で回す（`.github/workflows/article.yml`）。

### リポジトリ構成

```
plans/<slug>.md        # STEP 3の企画書（承認済みは status: approved）
drafts/<slug>.md       # STEP 5〜8の各段階の記事
articles/<slug>.md     # 完成記事
assets/<slug>/         # アイキャッチ・図解（Canvaから）
prompts/step*.md       # 各工程のプロンプト
seo/<slug>.json        # STEP 8のSEO情報
scripts/hatena_publish.py  # STEP 10の下書き登録スクリプト
templates/entry.html   # はてなブログ用HTMLテンプレート
.github/workflows/     # article.yml（執筆〜SEO）、publish.yml（下書き登録）
```

- `.github/workflows/` 配下は GitHub API からは書き込めない（403）。追加・更新は GitHub Web UI（ブラウザ）経由で行う。
- ワークフローは `permissions: contents: write` が必要（新規リポジトリの既定トークンは読み取り専用）。
- GitHub の再実行は元の head SHA を使い回す。修正を入れた直後の再実行では古いコードが走るので、修正後は新規実行すること。

### 開始のトリガー（STEP 1〜2）

- 開始方法は2つ。(1) このチャットでテーマや指示を送る。(2) コントロールパネルのスタートボタン。
- テーマが決まっていなくても、**方向性だけ**でスタートできる（例：「AIと仕事」「最近のAIエージェント」）。方向性だけの場合は、材料集めのブリーフの中で具体的なテーマ候補を出す。
- 材料集めには **last30days** スキルを使う（直近30日を Reddit / X / YouTube / Hacker News / GitHub / Polymarket などから調べ、関心・支持で評価してブリーフにまとめる）。銀次のカスタムスキルとして導入済み（v4.8.1）。Reddit / Hacker News / Polymarket / GitHub は設定なしで使える。X / YouTube / TikTok などは初回設定が必要。
- 開始を受けたら銀次がブリーフを持ってきて、承認をもらってから企画・執筆に進む。

### 文章のルール

- 文体は「だ・である」調で統一する。「です・ます」調は使わない。次回以降の記事も同じ。
- 全体で2000〜2500字程度を目安にする。
- 読者にはプログラミング・コーディング初心者も含む。記事の要点は「勉強しなくてもAIを使えば作れた」という話。アーキテクチャ中身の解説を詳しくしすぎない。
- 実際に使ったコマンドやURLは記事に書かない。
- 図やイラストは記事中の画像参照（`![説明](assets/<slug>/<ファイル名>.png)`）で入れられる。公開スクリプトがフォトライフへ上げて差し替える。
- 文体・読者・図の扱いは企画の時点で決めること（試作記事では最終確認で後から決まった）。

### コントロールパネル

- 「AIブログ コントロールパネル」（Space）。テーマ設定のブロック、現在の進捗（「いまここ」）、12工程の全体図、判断ポイントが入っている。
- パネルのスタートボタンは開始トリガー。押すと開始リクエストが記録され、銀次が10分ごとの見回りで拾って材料集めを始める。チャットで直接送った場合はすぐ始める。
- 銀次は作業の節目ごとにパネルの進捗を更新する。

### 記事テンプレート（STEP 10〜11）

- `templates/entry.html`。白黒ミニマルのデザイン（Canvaテンプレート「黒と白 洗練されたシンプル コピーライター／エディター フリーランス ウェブサイト」を参考にしたもの）。
- 差し込み位置: `{{category}}`（上の黒帯）、`{{eyecatch}}`（フォトライフ記法）、`{{content}}`（記事HTML）、`{{title}}`（任意）。
- 見出しの装飾は `scripts/hatena_publish.py` が行う。h2は黒背景＋白文字、h3は太字＋黒の左ボーダー。
- テンプレートの差し込み位置はそれぞれちょうど1回でなければならない（`{{eyecatch}}` / `{{content}}` は必須1回、`{{title}}` / `{{category}}` は0〜1回）。違う場合はスクリプトが失敗して止まる（記事が重複して入る事故の防止）。テンプレートが無い場合はアイキャッチ＋本文の既定レイアウトにフォールバックする。
- はてなブログのテーマがページ全体の見た目を決める。テンプレートのインラインスタイルは記事本文の中だけに効く。

### 下書き登録（STEP 10）

- `scripts/hatena_publish.py`（stdlib + `markdown`）。フォトライフにアイキャッチを上げて記法を取得 → 記事MarkdownをHTMLに変換してテンプレートにはめ込む → ブログAtomPubへ `<app:draft>yes</app:draft>` でPOST。下書きのみ。公開はしない。記事中の `![説明](assets/...)` はフォトライフへ上げて記法に差し替える。記事が `.html` の場合は完成済みの本文としてそのまま登録する（Markdown変換・テンプレート・アイキャッチなし）。
- `.github/workflows/publish.yml`。入力 `article` / `image`（既定値は1本目の記事とアイキャッチ）で、どの記事・画像を出すか指定できる。
- 注意: 画像などのバイナリファイルは GitHub API から push できない。API のファイル更新は `content` を base64 エンコードするため、あらかじめ base64 化した内容を渡すと二重エンコードされて文字化けする（2026-12-02 の失敗例）。バイナリはブラウザの Web UI からアップロードすること。
- Secrets: `HATENA_ID`、`HATENA_API_KEY`、`HATENA_BLOG_DOMAIN`。
- AtomPub について: 現在のはてなブログ詳細設定ページに AtomPub のオン／オフ切替は**ない**。AtomPub は常に利用可能。APIキーはアカウント設定にある（設計図の「AtomPubを『使用する』にする」は古い記述）。
- 過去のつまずき: Secrets の `HATENA_BLOG_DOMAIN` に余分な1文字が入っていて、ブログAtomPubへのPOSTが 404 になっていた（フォトライフは 201 で成功していた）。スクリプトはドメインを正規化するようにしてある。

### 最終確認（STEP 11）

- 下書きができたら銀次がリンクをチャットで見せる。みつさんははてなブログの**下書きプレビュー**で読んで、修正すべき点があればこのチャットで指示する。銀次が直して下書きを更新する。
- Canva上で最終校正する案は検討してやめた。Canvaは画像・PDFでしか書き出せず、文章を読み戻すと見出し・段落の区別が崩れて、直した内容を記事に正しく戻せないため。Canvaの見た目ははてなの実際の表示とも違う。Canvaの役割はアイキャッチ制作のまま。
- 公開の判断はみつさんが行う。自動公開はしない。

### アイキャッチ（STEP 9）

- Canvaで制作（1200×630）。1本目のデザイン（DAHcjHQBS2A）は右側に小さな文字化け風のコード断片があるが、みつさんがそのまま承認済み。

## 検証済みの実績（2026-12-02）

- Phase 1: OpenCodeのインストール＋無料DeepSeekモデル呼び出しが GitHub Actions で動く（実行 #4、ID 46805127911、12:47 JST、19秒）。
- Phase 2: 執筆〜SEOが一気通貫で動く（実行 #3、ID 46810383674、13:38 JST、7分50秒）。コミット 6c61b4b で記事（4451文字）・下書き×2・ファクトチェック・SEO JSONを push。
- 1本目の記事: 「無料のAIだけでブログ記事を作る仕組みを作ってみた」（`articles/01-ai-blog-system.md`、9節＋出典）。企画書は `plans/01-ai-blog-system.md`、承認済み。
- 下書き登録: 実行 #5（ID 46818449110、14:38 JST）で旧ブログに下書き作成。実行 #6（ID 46845967849、17:56 JST）で白黒テンプレート版の下書き作成。実行 #7（ID 46848568328、18:11 JST）で新ブログ（arakisigerunews.hateblo.jp）に下書き作成。
- 修正版: 実行 #8（ID 46868013190、20:07 JST）は失敗（図ファイルが base64 文字列化していたためフォトライフが 500）。実行 #9（ID 46869391162、20:16 JST）で成功（アイキャッチ＋図の両方 201）。下書き: https://arakisigerunews.hateblo.jp/entry/2026/12/02/201602
- 決定稿: 1本目はみつさん作の HTML 版（7節、2,242字、CSS の図入り）が最終版。`articles/01-ai-blog-system.html`。実行 #10（ID 46873865192、20:42 JST）で成功。決定稿の下書き: https://arakisigerunews.hateblo.jp/entry/2026/12/02/204243
- ブログ移行: 2026-12-02 18:11 JST、対象ブログを arakisigeru.hatenablog.com（「荒木茂 KICK NEWS」）から arakisigerunews.hateblo.jp（「荒木茂今日のニュース」）に変更。Secrets を入れ替えて実行 #7 で確認済み。旧ブログの下書きも残っている。

## まだ決まっていないこと

- ブログの立ち上げ自体をするかどうか。
- 投稿頻度の目安（週1本か、月2〜3本か）。

## 参考

- 設計図: 「AIブログ制作システム 全体設計図 Ver.1.2」
- 設計の詰めメモ: `design-tightening-20261202.md`（ローカル）
- ワークフロー全体図・コントロールパネル: Space（「AIブログ ワークフロー全体図」「AIブログ コントロールパネル」）
- 1本目の企画書: `plans/01-ai-blog-system.md`
