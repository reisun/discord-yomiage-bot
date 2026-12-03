# RX 9070 XT / Docker Desktop Ollama検証記録

この文書は2026-12-01の移行前検証の記録です。現在は同一Compose内のOllamaを本番利用しており、通常運用は [接続・運用設計](ollama-connection.md) を参照してください。検証用コンテナ・モデルvolume・専用イメージ・ネットワークは検証後に削除済みです。以下の構成・コマンドは、必要時に検証環境を再構築するための履歴であり、通常の起動手順ではありません。

## 結論（2026-12-01）

Windows版Ollamaを推論サーバーとして使わず、Docker Desktop内のOllamaでRX 9070 XTを使ったDecision APIが動作した。WSLの `/dev/kfd` は存在しないため、AMD ROCDXGをコンテナ内に導入し `/dev/dxg` と `libdxcore.so` を利用した。ホストへのパッケージ追加、Windows SDK・`/mnt/c` の参照は不要。

稼働中Botの設定・コンテナ・Windows版Ollamaは変更していない。検証終了時点では専用Ollamaを停止してモデル用volumeと検証イメージを保持したが、本番移行後にこれらの検証用リソースは削除した。Windows版Ollamaプロセスへの依存はないが、WindowsのAMD GPUドライバ、WSL GPU-PV、Docker Desktopには依存する。

## 構成

- `compose.ollama-dxg.yml` は独立したComposeプロジェクト `yomiage-ollama-dxg-test`。通常の `docker-compose.yml` と結合しない。
- `docker/ollama/Dockerfile` はWindowsと同じOllama 0.40.16のROCm版をdigest固定で使用。公式ROCDXG v1.2.2のdebをSHA256検証し、イメージ内だけに展開する。
- ROCm 7.2バックエンド＋`HSA_ENABLE_DXG_DETECTION=1`。`/dev/dxg` とread-onlyのDXCoreライブラリだけを渡す。`/dev/kfd`、`/dev/dri`、privileged、`--gpus all` は使用しない。
- 独立volume `yomiage-ollama-dxg-test_models` にモデルをpullし、本番モデル領域はマウントしない。
- APIはホストの `127.0.0.1:11435` 限定。benchmarkは同じ専用Composeネットワークから `http://ollama:11434` に接続する。Discordのsecretや本番 `.env` は読み込まない。
- コンテキスト長8192をWindowsに合わせる。通常リクエストは既存実装の750ms制限・同じ指示・同じ候補説明。ロードは別途120秒まで許容。クラウド機能は無効化。

Docker Desktopの公式GPU機能説明はNVIDIAが対象であり、このAMD構成は本環境で実測した検証構成。別のWindowsドライバ、WSL、Docker Desktop版での動作は保証しない。

## 再実行

以下はリポジトリルートで実行する。本番Composeの `up` やBotの再起動は不要。

```bash
ls -l /dev/dxg /usr/lib/wsl/lib/libdxcore.so
docker compose -f compose.ollama-dxg.yml config --quiet
docker compose -f compose.ollama-dxg.yml build ollama benchmark
docker compose -f compose.ollama-dxg.yml up -d ollama
docker compose -f compose.ollama-dxg.yml exec -T ollama ollama pull tev1:0.8b
```

初回pullはネットワークアクセスが必要。以後の推論はローカルで行う。WindowsとDockerを同じbenchmarkコンテナから順番に測定する。

```bash
docker compose -f compose.ollama-dxg.yml run --rm --no-deps \
  --user "$(id -u):$(id -g)" benchmark \
  --host http://host.docker.internal:11434 --target systemone=tev1:0.8b \
  --output docs/benchmarks/windows-new.json

docker compose -f compose.ollama-dxg.yml run --rm --no-deps \
  --user "$(id -u):$(id -g)" benchmark \
  --host http://ollama:11434 --target systemone=tev1:0.8b \
  --output docs/benchmarks/docker-dxg-new.json

docker compose -f compose.ollama-dxg.yml exec -T ollama ollama ps
docker compose -f compose.ollama-dxg.yml logs --no-color ollama
```

GPU使用はデバイスの存在だけで判定しない。ログに `library=ROCm`、`AMD Radeon RX 9070 XT`、`compute=gfx1201`、`offloaded 26/26 layers to GPU` があり、`ollama ps` が `100% GPU`、結果JSONの `metadata_after.ps` に `size_vram > 0` があることを確認する。CPUフォールバックはGPU検証成功として扱わない。`/sys/class/kfd/kfd/topology/nodes` 不在のdebugログは本環境では非致命的だった。

終了時は専用サービスのみ停止する。volume/imageは削除しない。

```bash
docker compose -f compose.ollama-dxg.yml stop ollama
```

## 測定条件と結果

既存の合成48文×2回＝96件。seed=20261003、文章順・候補順・fixture SHA256・プロンプトは両測定で同一。モデルは両方Q8_0の `tev1:0.8b`、digest `abc31fdb0bf52506cc47091145ac19c4cfb509b73a6841789324f9e32200c099`、Ollamaは両方0.40.16、コンテキスト8192。warmupを通常判定の時間から除外し、HTTP全体の時間を測定した。

| 指標 | Windows | Docker ROCDXG |
|---|---:|---:|
| 有効応答 | 96/96 | 96/96 |
| 有効かつ750ms未満 | 96/96（100%） | 96/96（100%） |
| 期待スタイル一致率 | 88/96（91.7%） | 88/96（91.7%） |
| 中央値 | 37.9ms | 34.3ms |
| p95 | 48.1ms | 39.2ms |
| 最大 | 51.8ms | 45.2ms |
| モデルのVRAM配置量（API） | 1,305,655,377 bytes | 1,305,655,377 bytes |

Dockerの中央値は約3.6ms（9.4%）短く、p95は約8.9ms短かった。ただし各環境1セットずつの測定であり、経路（Docker→WindowsとDocker内通信）も異なる。GPUそのものやバックエンドだけの速度差とは解釈しない。稼働中BotとWindowsモデルを維持したため、GPUは完全には独占していない。同じGPUに両モデルがロードされた状態で、ベンチマークは逐次実行した。長時間・高負荷・同時リクエストへの保証ではない。

Docker初回の2候補smokeはロード込み約4.06秒で「悲しいのだ」→「なみだめ」を正常応答した。通常750ms制限とは別の確認であり、初回ロードに750msを保証するものではない。smokeの生レスポンス・`/api/ps`、GPUログ抜粋、両96件の全判定・時間は以下に保存した。

- `docs/benchmarks/docker-dxg-smoke-2026-12-01.json`
- `docs/benchmarks/docker-dxg-gpu-2026-12-01.log`
- `docs/benchmarks/windows-2026-12-01.json`
- `docs/benchmarks/docker-dxg-2026-12-01.json`

本番Botは前後ともID `0947acef79c293f892724a20e2de8ac2ad0b0cccc6c5c02400057b38eb789185`、起動時刻 `2026-11-14T01:29:42.744290007Z`、`OLLAMA_HOST=http://host.docker.internal:11434`、`OLLAMA_MODEL=tev1:0.8b`。移行は本検証の対象外。

## 公式資料

- [AMD ROCDXG：prebuilt debとWSLコンテナのフラグ](https://github.com/ROCm/librocdxg)
- [Ollama Docker](https://docs.ollama.com/docker)
- [Ollama GPU対応](https://docs.ollama.com/gpu)
- [Docker Desktop GPUサポートの範囲](https://docs.docker.com/desktop/features/gpu/)
