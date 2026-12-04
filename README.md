# discord-yomiage-bot

Discord テキストチャンネルのメッセージを VOICEVOX で音声合成し、音声チャンネルで読み上げる bot。

## セットアップ

1. `.env.example` を `.env` にコピーし、`DISCORD_TOKEN` を設定
2. Docker DesktopのWSLバックエンドで `/dev/dxg` と `/usr/lib/wsl/lib/libdxcore.so` があることを確認する（RX 9070 XT）
3. `.env` の `OLLAMA_HOST=http://ollama:11434`、`OLLAMA_API_MODE=systemone`、`OLLAMA_MODEL=tev1:0.8b` を設定する
4. `docker compose up -d --build` で起動。Ollamaが正常になるまで待ち、Ollamaコンテナ内で初回モデル取得を済ませてからBotを起動する（専用initコンテナは不要）

## Ollama 接続

Bot・VOICEVOX・Ollamaを同じComposeの別サービスとして起動します。Botは `http://ollama:11434` に接続し、Windows版Ollamaは不要です。OllamaのAPIポートはホストに公開しません。モデルは専用volumeに保持し、既存モデルがあれば起動時の再ダウンロードはしません。

自動判定は `/v1/systemone` に「ノーマル」を含む候補を渡し、通信失敗・不正出力・0.75秒タイムアウト時は通常スタイルへ戻ります。明示したスタイルは優先します。接続先は `.env` の `OLLAMA_HOST` で上書きできます。

従来の Qwen を使う場合は `OLLAMA_API_MODE=generate` と `OLLAMA_MODEL=qwen3.5:2b` を設定すると `/api/generate` に切り替わります。`OLLAMA_MODEL` 未指定時は、`systemone` では `tev1:0.8b`、`generate` では `qwen3.5:2b` を使います。

接続方式・確認・復旧手順は [Ollama 接続設計](docs/ollama-connection.md) を参照してください。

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

現在は同じDocker Compose内のOllamaを本番利用しています。起動・動作確認・復旧手順は [接続・運用設計](docs/ollama-connection.md) を参照してください。

[Windows版との比較記録](docs/docker-ollama-dxg.md) は本番移行前の検証履歴です。検証用コンテナ・volume・専用イメージ・ネットワークは削除済みで、通常運用で検証用Composeを起動する必要はありません。
