# discord-yomiage-bot

Discord テキストチャンネルのメッセージを VOICEVOX で音声合成し、音声チャンネルで読み上げる bot。

## セットアップ

1. Docker Compose 2.20.0 以降を使用します。初回だけ `.env.example` を `.env` にコピーし、`DISCORD_TOKEN` を設定します。
2. 下表に従って `.env` の2項目を設定します。既存の設定で内蔵版を使い続ける場合も `COMPOSE_PROFILES=ollama` を追加してください。
3. `docker compose up -d --build` で起動します。通常構成では GPU や WSL は不要です。

## Ollama 接続

| 構成 | .env のプロファイル | .env の接続先 |
|---|---|---|
| 内蔵（設定例の既定） | `COMPOSE_PROFILES=ollama` | `OLLAMA_HOST=http://ollama:11434` |
| 外部 | `COMPOSE_PROFILES=` | `OLLAMA_HOST=http://host.docker.internal:11434` など、Bot から届く URL |
| 無効 | `COMPOSE_PROFILES=` | `OLLAMA_HOST=` |

無効時も空の設定行を残してください。Bot は Ollama に接続せず、話し方は指定したスタイルか、選択したボイスのノーマル（なければ先頭）です。外部利用時はあらかじめ接続先のモデルと API を準備します。外部と無効の構成では Bot と VOICEVOX だけが起動します。

内蔵版では Ollama のモデル準備後に Bot を起動します。API はホストに公開せず、モデルは専用ボリュームに保持します。内蔵版から切り替える場合は旧サービスが残るため、設定変更後に `docker compose up -d --build bot` で Bot の起動を確認し、`docker compose --profile ollama stop ollama` を実行してください。モデルは削除されません。

自動判定は `/v1/systemone` に「ノーマル」を含む候補を渡し、通信失敗・不正出力・0.75秒タイムアウト時は通常スタイルへ戻ります。明示したスタイルは優先します。接続先は `.env` の `OLLAMA_HOST` で上書きできます。

従来の Qwen を使う場合は `OLLAMA_API_MODE=generate` と `OLLAMA_MODEL=qwen3.5:2b` を設定すると `/api/generate` に切り替わります。`OLLAMA_MODEL` 未指定時は、`systemone` では `tev1:0.8b`、`generate` では `qwen3.5:2b` を使います。

接続方式・確認・復旧手順は [Ollama 接続設計](docs/ollama-connection.md) を参照してください。

## Python 依存の管理

`pyproject.toml` と `uv.lock` を一緒に Git 管理します。通常のビルドでは `uv sync --locked --no-dev --group image-tools` を使います。定義とロックが合わない場合はビルドを停止します。仮想環境は `/opt/venv` に置き、`/app` をマウントしたテスト時も同じ Python を使います。起動時には依存を更新しません。

移行時の基準は Python 3.11.18、discord.py 2.7.1、davey 0.1.5 です。davey 0.2.1 では合成に成功しても Discord で音声が届かず、0.1.5 に戻すと復旧したため明示的に固定しています。`image-tools` は稼働版のパッケージ管理ツールを維持するためのグループです。

依存更新は機能変更と分けます。以下は稼働中の Bot に触れず、現在の Bot イメージに含まれる uv で指定パッケージだけを更新する例です。初回や uv 移行前の環境では、先に下記の検証用イメージを作成します。

~~~sh
docker build -t discord-yomiage-bot:check .
docker run --rm --user "$(id -u):$(id -g)" -e HOME=/tmp -v "$PWD:/app" discord-yomiage-bot:check uv lock --upgrade-package aiohttp
git diff -- pyproject.toml uv.lock
~~~

更新後は再ビルドとテストを実施します。音声関連の更新では実際の Discord ボイスチャンネルで読み上げを確認します。Python と uv のイメージは Dockerfile のタグとダイジェストを併せて更新します。APT で取得する FFmpeg などは uv.lock の対象外です。

## 検証

```bash
docker compose config --quiet
docker compose build bot
docker compose run --rm --no-deps -v "$PWD:/app:ro" bot python -m unittest discover -s tests -v
```

比較は [Ollama 接続設計](docs/ollama-connection.md) のコマンドで再実行できます。[比較結果](docs/ollama-comparison.md) に採用理由を記載しています。

## コマンド

| コマンド | 説明 |
|---------|------|
| `/yo_join` | 音声チャンネルに参加して読み上げ開始 |
| `/yo_leave` | 音声チャンネルから退出 |
| `/yo_voice <ボイス名> <話し方>` | 自分の読み上げボイスを変更（オートコンプリート対応） |
| `/yo_speakers` | 利用可能なボイス一覧を表示 |

## デフォルトボイス

全ユーザー共通でずんだもん（`/yo_voice` で個別に変更可能）

## クレジット

- 音声合成: [VOICEVOX](https://voicevox.hiroshiba.jp/)
- VOICEVOX: ずんだもん

## Ollamaの運用・検証記録

起動・動作確認・復旧手順は [接続・運用設計](docs/ollama-connection.md) を参照してください。

[Windows版との比較記録](docs/docker-ollama-dxg.md) は本番移行前の検証履歴です。検証用コンテナ・volume・専用イメージ・ネットワークは削除済みで、通常運用で検証用Composeを起動する必要はありません。
