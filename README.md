# note-semi-auto

note に載せる記事の「下書き」までを自動で作るツールです。
**noteへの投稿はしません。** 人間が下書きを読み、自分で試した結果を書き足してから公開します。

方針の根拠は調査レポート `ai_note.md`(Google Drive「AI自動作成・半自動化」フォルダ)です。
完全自動の量産投稿は note のスパム対策(2026年2月強化)と規約に触れるため、このツールは「下書き保存」で止めています。

## 流れ

```
RSSフィード ──collect──▶ data/items.jsonl ──draft(Claude)──▶ drafts/*.md ──人間──▶ note で公開
```

1. `collect`: 設定したフィードから新しい記事を集めます(URLで重複を除きます)。
2. `draft`: 未処理の記事を新しい順に、1回最大3件まで Claude で下書きにします。
3. 下書きには次が入っています。
   - 冒頭のAI利用表記(Amazonアソシエイトの2026年4月改定ルールにも対応)
   - `【要追記: …】` の目印(自分で試した結果・体験を書く場所)
   - 末尾に公開前チェックリスト(HTMLコメント)

## 無料で使う(APIキーなし)

Claude API(従量課金)を使わずに回す方法です。下書きの本文は Claude Code か claude.ai に書いてもらいます。

```bash
note-semi-auto collect             # 記事を集める
note-semi-auto export --count 1    # 新しい1件から「下書きの元ファイル」を drafts/ に作る
```

できたファイルを Claude Code で開き、次のように頼みます。

> drafts/〇〇.md の BODY の目印を、ファイル内の「下書きの書き方」に従って本文に置き換えて。書き終えたら書き方のコメントを消し、status を draft にして。

その後は通常どおり、自分で【要追記】を埋めて公開前チェックをしてから note に貼り付けます。

## 使い方(Windows / Mac 共通)

```bash
# 1. インストール(Python 3.11 以上)
pip install -e .

# 2. 設定ファイルを作る
copy config.example.toml config.toml     # Mac は cp

# 3. (API を使う場合だけ)Claude API の認証
ant auth login        # または 環境変数 ANTHROPIC_API_KEY を設定

# 4. 実行
note-semi-auto collect   # 収集だけ
note-semi-auto list      # 未処理の記事を確認
note-semi-auto export    # APIなし: 下書きの元ファイルを作る
note-semi-auto draft     # APIあり: Claude API で下書きまで作る
note-semi-auto run       # collect → draft を続けて
note-semi-auto check drafts\〇〇.md        # 公開前チェック(【要追記】の残り、AI利用表記など)
note-semi-auto published drafts\〇〇.md --url https://note.com/…   # 公開した記録を残す
```

`config.toml` の `[[feeds]]` に収集したいフィードを追加してください。
`[collect]` の `include_keywords` / `exclude_keywords` で、タイトルと要約のキーワードによる絞り込みができます。

## 連載小説を note に貼る

各話ファイル(`NN_第N話_タイトル.md`)から、「---本文ここから---」〜「---本文ここまで---」の本文と末尾のAI利用表記だけを抜き出します。

```bash
note-semi-auto novel "G:\マイドライブ\AI自動作成・半自動化\小説_終着駅の落とし物係" --out note貼り付け用
note-semi-auto check "G:\マイドライブ\AI自動作成・半自動化\小説_終着駅の落とし物係"
```

`note貼り付け用\NN_第N話_….txt` の中身をそのまま note の本文に貼り、表示されたタイトル欄とハッシュタグを入れます。

## 毎日自動で動かす

`scripts\windows\daily.ps1` を Windows タスクスケジューラに登録します。手順は `docs/定期実行.md` を見てください。

## 費用の目安

既定のモデルは `claude-opus-5-5`(入力 $4 / 出力 $20 / 100万トークン)です。
下書き1本はおよそ入力2千・出力3千トークンなので、1本あたり約 $0.07(約11円)の見込みです(未実測)。
安くしたい場合は `config.toml` の `model` を `claude-sonnet-5-5` などに変えられます。

## テスト

```bash
pip install -e ".[dev]"
pytest
```

0.3.0 から、ツールが起動時に文字コードを UTF-8 に切り替えます。それでも文字化けするときは、実行前に次を打ってください。

```powershell
[Console]::OutputEncoding=[Text.Encoding]::UTF8
$env:PYTHONIOENCODING='utf-8'
```

テストは Claude API を呼びません(偽のクライアントを使います)。

## まだやっていないこと

- note エディタへの下書き自動保存(Playwright)。次の版で検討します。

詳しくは `docs/要件定義書.md` と `docs/引き継ぎ書.md` を見てください。
