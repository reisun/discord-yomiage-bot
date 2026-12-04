# Ollama 接続・スタイル判定

## 接続先

Botは同一ComposeのOllamaサービス `http://ollama:11434` を呼ぶ。`OLLAMA_HOST` で上書き可能。RX 9070 XTはDocker Desktop＋WSLの `/dev/dxg` とread-onlyの `libdxcore.so` を介し、ROCm＋ROCDXGで利用する。Windows版Ollamaプロセス・内部プロキシ・共有ネットワークは不要。Windows AMDドライバとWSLは引き続き必要。

OllamaはAPIをホストへ公開せず、専用volume `ollama-models` にモデルを保持する。Ollamaコンテナ内の起動スクリプトがサーバーを起動し、`OLLAMA_MODEL`（既定 `tev1:0.8b`）の存在を確認、不在時だけpullする。healthcheckは指定モデルを参照できることを確認し、成功後にBotが起動する。専用のinitコンテナは使用しない。取得失敗時はOllamaの起動処理が失敗して再起動され、Botは準備完了を待つ。原因を直して `docker compose up -d` を再実行する。既存モデルがあれば起動時のregistry接続は不要。healthcheckはGPU推論の保証ではない。

共通イメージのDockerfileは `docker/ollama/Dockerfile`。Ollama 0.40.16のdigestとROCDXG v1.2.2のchecksumを固定する。GPU詳細と初回の比較結果は [検証記録](docker-ollama-dxg.md) を参照。

## Decision API

`OLLAMA_API_MODE=systemone`（既定）で `/v1/systemone` を利用する。Ollama 0.35以降と対応モデルが必要。`OLLAMA_MODEL` 未指定時は `tev1:0.8b`。ボイスが持つスタイル名を `questions.style.criteria` に渡し、文章は `state` に渡す。文章中の指示を実行せず、自然な読み方を選ぶよう指定する。

`answers.style.type=choice` かつ `choice` が候補内の文字列である場合だけ採用する。確率の集中度を表す `confidence` を正解率として扱わず、未検証のしきい値で分岐しない。候補は重複を除いて2〜24件。0件は失敗扱い、1件はAPIを呼ばずそのスタイルを使用し、24件超では通常スタイルに戻す。

自動選択には「ノーマル」も含め、感情のない文章を非ノーマルへ強制しない。明示的に選ばれた話し方は自動判定より優先する。ボイスにスタイルがない場合は既定speakerを使用する。

選択指示は、話者の感情と意図する読み方に最も近い候補を選ぶよう指定し、短文・口語も対象にする。「感情が不明ならノーマル」という指示は設けない。ノーマルは事実説明・通常の情報・感情的に中立な文章として説明する。なみだめには悲しみ・孤独・傷つき・見捨てられた気持ち・落胆、ツンツンには怒り・苛立ち・抗議も含める。ツンツンは怒り専用の音声ではなく、ずんだもんにある候補の中で近い表現として選ばれる。ヒソヒソには秘密の情報共有・ここだけの話を含める。感情を独立分類する二段階方式には変更していない。

通常判定のHTTPタイムアウトは合計0.75秒。通信失敗・不正応答・タイムアウトは `None` を返し、そのボイスのノーマル（なければ先頭スタイル）へ戻す。文字列の生成結果から番号を抽出する処理はDecision APIでは使わない。

## ロード・常駐

起動時は2候補のDecision APIリクエストでモデルをロードする（最大120秒）。`keep_alive=10m` と4分ごとの同APIリクエストで常駐を維持する。初回ロードの速度は通常判定の0.75秒制限と分けて評価する。終了時はkeepalive taskをキャンセルして待機し、HTTP sessionを閉じる。Discord再接続時にkeepalive taskを重複作成しない。

## 従来API・復旧

`OLLAMA_API_MODE=generate` と `OLLAMA_MODEL=qwen3.5:2b` で `/api/generate` を使う。番号生成・ランダムな候補順・モデル別設定は従来方式を維持する。モデル未指定時の既定は `qwen3.5:2b`。

接続失敗時に外部APIや別モデルへ自動送信しない。文章は設定したローカル Ollama に送る。

## 検証・反映

1. `docker compose config --quiet`、READMEのunittest、`git diff --check` を行う。
2. 現在のBotイメージID・commit・モデル/APIモード・接続先を記録する。
3. `docker compose build ollama`、`docker compose up -d ollama` でモデル準備まで行う。
4. `docker compose logs ollama` でモデル準備完了、同ログでRX 9070 XT/gfx1201/ROCm、推論後に `ollama ps` で100% GPUを確認する。
5. `.env` の `OLLAMA_HOST=http://ollama:11434`、`OLLAMA_MODEL=tev1:0.8b` を設定し、`docker compose up -d --build --no-deps bot` でBotを更新する。
6. warmup・Bot readyと、Bot内からのスタイル判定およびVOICEVOX音声生成を確認する。

Windows版へ戻す場合は `.env` を `OLLAMA_HOST=http://host.docker.internal:11434`、`OLLAMA_MODEL=tev1:0.8b`、`OLLAMA_API_MODE=systemone` にし、`docker compose up -d --no-deps bot` を実行する。Ollamaサービスは `docker compose stop ollama` で停止できる。Botコードも戻す必要があれば、旧イメージをローカルoverrideの `image` に指定して `--no-build --no-deps bot` で起動する。volumeやWindows側モデルを削除する必要はない。

2026-12-02の切り替え前イメージ: `sha256:feffdb78208bc61e905163c75326c6f7d3bf1b6c78ab566ea8cae91e0f0b22e5`。切り替え前commit: `37a4200`。モデルとAPIモードは変更しない。

## 比較の再実行

例文は `tests/fixtures/voice_styles.json` の合成文章48件。基本感情6候補24件、実際のずんだもん8スタイル候補24件。各例文を2回、固定seedで文章順と候補順を変更し、全モデルで同じ候補順を使う。期待ラベルは読み方の意図であり、客観的な唯一の正解ではない。

```bash
docker compose run --rm --no-deps -v "$PWD:/app" --user "$(id -u):$(id -g)" bot \
  python scripts/compare_ollama.py \
  --target generate=qwen3.5:2b \
  --target systemone=tev1:4b \
  --target systemone=tev1:0.8b \
  --output docs/benchmarks/ollama-new.json
```

モデルは順次ロードし、warmupを通常判定時間から除外する。全例文に両APIでノーマルを含めるため、ノーマルを除外していた旧botそのものの精度との比較ではない。結果にはfixture hash、モデルdigest、Ollamaバージョン、ロード情報、全判定、グループ別・ラベル別一致率、通常判定のp50/p95/最大応答時間を保存する。未応答は一致率・有効応答率を下げる。

合成例文への一致率は実際のDiscord会話の精度保証ではない。短文、皮肉、複数感情などは別途評価が必要。

参考: [Ollama Decision API](https://docs.ollama.com/capabilities/decision)、[Tev1モデル仕様](https://ollama.com/library/tev1)。

## 2026-12-02 反映結果

同一ComposeのOllamaへ切り替え済み。Botの接続先 `http://ollama:11434`、モデル `tev1:0.8b`、systemone、通常判定750ms。Ollama healthy、init正常終了、Bot warmupとDiscord readyを確認。RX 9070 XTに26/26層を配置し、`ollama ps` は100% GPU、約1.3GB。

実際のBotコンテナ内のクライアントと `_get_speaker` を用い、「寂しいのだ」→ずんだもん・なみだめ（speaker 76）で57,388 bytes、「会議は明日なのだ」→ノーマル（speaker 3）で68,140 bytesのRIFF/WAVをVOICEVOXから生成した。これはVCでの音声再生を伴わない経路確認であり、実際のDiscord投稿から再生完了までを確認したものではない。

切り替え後の既存96件は有効応答・750ms以内とも96/96、期待スタイル一致率91.7%、p95約34ms。全結果は `docs/benchmarks/compose-ollama-2026-12-02.json`。既存17テスト・Compose設定・差分チェックも成功。VOICEVOXとWindows版Ollamaは停止・再起動していない。Windows版のモデルは使われなくなると既存keep_alive期限後にアンロードされる。本構成ではWindows版Ollamaの起動は不要。

## 起動処理の統合

Ollamaのサーバー起動・モデル確認・必要時の取得は `docker/ollama/start.sh` に統合した。`ollama-init` は廃止し、BotはOllamaのモデル準備完了をhealthcheckで待つ。既存volumeとモデルはそのまま利用する。古い停止済みinitコンテナは `docker rm discord-yomiage-bot-ollama-init-1` で削除できる。

2026-12-04反映時、既存モデルを再取得せず `Ollama model already available` → `Ollama model ready` → healthyとなることを確認。Bot内から `tev1:0.8b` のsystemone正常応答と100% GPU利用を確認し、停止済みの旧initコンテナを削除した。未取得時のpull・pull失敗時のサーバー終了・取得済みモデルのスキップ・SIGTERM処理は起動スクリプトのテストで確認し、既存分を含む20テストが成功。初期化専用コンテナや新しいvolumeは作成していない。

起動処理統合前のOllamaイメージは `sha256:6e32bfaac4d1a8137c998b56113dcb4bfd06a95c4302f599af82b31b4af847ca`。復旧時はローカルoverrideのOllama `image` にこの旧版を明示して `--no-build --no-deps ollama` で戻せる。モデルvolumeは変更・削除しない。
