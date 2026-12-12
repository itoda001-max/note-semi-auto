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

## 使い方(Windows / Mac 共通)

```bash
# 1. インストール(Python 3.11 以上)
pip install -e .

# 2. 設定ファイルを作る
copy config.example.toml config.toml     # Mac は cp

# 3. Claude API の認証
ant auth login        # または 環境変数 ANTHROPIC_API_KEY を設定

# 4. 実行
note-semi-auto collect   # 収集だけ
note-semi-auto list      # 未処理の記事を確認
note-semi-auto draft     # 下書きを作る
note-semi-auto run       # collect → draft を続けて
```

`config.toml` の `[[feeds]]` に収集したいフィードを追加してください。

## 費用の目安

既定のモデルは `claude-opus-5-5`(入力 $4 / 出力 $20 / 100万トークン)です。
下書き1本はおよそ入力2千・出力3千トークンなので、1本あたり約 $0.07(約11円)の見込みです(未実測)。
安くしたい場合は `config.toml` の `model` を `claude-sonnet-5-5` などに変えられます。

## テスト

```bash
pip install -e ".[dev]"
pytest
```

テストは Claude API を呼びません(偽のクライアントを使います)。

## まだやっていないこと

- note エディタへの下書き自動保存(Playwright)。次の版で検討します。
- 定期実行(タスクスケジューラ / cron)の設定例。

詳しくは `docs/要件定義書.md` と `docs/引き継ぎ書.md` を見てください。
