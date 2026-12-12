# karukan-server-macos

Apple Silicon Mac 向けの [Karukan](https://github.com/togatoga/karukan) 変換サーバーです。dojou などのクライアントが `karukan-imserver` を子プロセスとして起動し、標準入出力で改行区切りの JSON-RPC 2.0 をやり取りします。

## インストールと確認

```sh
brew install dojou-dev/tap/karukan-server-macos
karukan-imserver --version
brew test dojou-dev/tap/karukan-server-macos
```

`brew test` は一時ホームにテスト用のユーザー辞書を作り、入力、漢字候補の表示、選択、確定まで確認します。実行ファイルの場所は `command -v karukan-imserver` で確認できます。検証環境は Apple Silicon の macOS 26 です。

## 辞書と変換モデル

システム辞書は upstream Release の `dict.tgz` から取得できます。以下は現在のユーザー用の辞書をインストールまたは更新する手順です。

```sh
(
  set -eu
  tmp=$(mktemp -d)
  trap 'rm -rf -- "$tmp"' EXIT
  curl -fL --retry 3 -o "$tmp/dict.tgz" https://github.com/togatoga/karukan/releases/latest/download/dict.tgz
  tar -xzf "$tmp/dict.tgz" -C "$tmp"
  data="$HOME/Library/Application Support/com.karukan.karukan-im"
  mkdir -p "$data"
  install -m 644 "$tmp/dict.bin" "$data/dict.bin"
)
```

別パスは `config.toml` の `[conversion].dict_path` で指定できます。同じディレクトリの `user_dicts/` には Mozc 形式のユーザー辞書も置けます。[辞書の仕様](https://github.com/togatoga/karukan/blob/main/docs/dictionary.md)

通常は初回の初期化時に Hugging Face から変換モデルをバックグラウンド取得します。オフライン利用に備えて設定済みのモデルをすべて取得するには、オンラインの状態で次を実行します。

```sh
karukan-imserver --prefetch-models
```

ローカル GGUF を使う場合は `~/Library/Application Support/com.karukan.karukan-im/config.toml` の `[models]` に登録します。辞書とモデルは利用者が取得し、各配布元の利用条件が適用されます。[モデル設定](https://github.com/togatoga/karukan/blob/main/docs/configuration.md)

## ビルドと配布

GitHub Actions が毎日 upstream の `main` を確認し、完全 SHA に固定して Cargo.lock から `karukan-imserver` をビルドします。別の macOS ランナーでアーカイブのチェックサム、バイナリのアーキテクチャ、署名、リンク先、バージョン、JSON-RPC による辞書変換を検証し、成功した SHA を Release に公開します。手動実行では `publish` を選択すると公開できます。同じ SHA は重複配布しません。

Release の `build-info.txt` に upstream の SHA とバージョン、ビルド環境を記録します。アーカイブにはバイナリ、ライセンス表記、ビルド情報、変換テストが入っています。ダウンロード後は `shasum -a 256 -c SHA256SUMS` で照合できます。tap は公開済み Release を定期確認し、Homebrew でのインストールと変換テストに成功した Formula を反映します。[Homebrew tap](https://github.com/dojou-dev/homebrew-tap)

手元でビルドするには Rust、Xcode Command Line Tools、CMake、Python 3.11 以降、認証済みの GitHub CLI を用意します。次は upstream のクリーンなチェックアウトを使う例です。

```sh
./scripts/build.sh /path/to/karukan /path/to/output
```
