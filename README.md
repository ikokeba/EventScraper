# EventScraper

イベント情報をサイト横断で収集し、CSVに出力するツールです。uv で依存を管理し、設定ファイルでサイト別ルールと出力仕様を制御します。現状仕様を反映しています。

## セットアップ（Windows + uv）

```powershell
uv venv
. .venv/Scripts/Activate.ps1
uv pip install -r requirements.txt
```

## 設定

- `config/sources.yaml`: 収集対象のリストページURL（地域ごと）
- `config/rules.json`: ドメイン別の抽出ルール
- `config/app.yaml`: 実行パラメータとCSV出力設定

CSV 出力設定例（app.yaml）
```yaml
csv:
  output_dir: "extracted_results"      # ルート出力ディレクトリ
  filename_pattern: "event_info_{datetime:%Y%m%d_%H%M%S}.csv"
  encoding: "utf-8-sig"
  delimiter: ","
  quote: "minimal"
  lineterminator: "CRLF"
  header: true
  columns: [event_title, event_date, location, description, page_url, extract_date, site_name]
  null_value: ""
  max_description_chars: 2000
  normalize_whitespace: true
```

## 使い方

すべてのエリアを実行（エリア別ディレクトリにCSV出力）
```powershell
python -m src.cli --all
```

キャッシュ無視で再抽出（精度検証・仕様変更時）
```powershell
python -m src.cli --all --force
```

特定エリアのみ
```powershell
python -m src.cli --area Osaka
```

出力先を一時的に切替
```powershell
python -m src.cli --all --out tmp_out
```

## 実装ハイライト（現状）

- リストページは常にリンク抽出、詳細ページはハッシュキャッシュで再処理抑止
- ルール解決で `www.` フォールバック（例: `www.walkerplus.com` → `walkerplus.com`）
- 正規化
  - event_date: 「開催日/期間/日時」の近傍から日付/期間のみ抽出、`YYYY/MM/DD` 形式（範囲は `~`）
  - location: 住所優先。駅/「トップ」「料金」「地図」等で打切り、地域前置詞を除去
  - description: meta description 優先。Walkerplus は先頭1文に短縮
  - event_title: 末尾「の基本情報」を除去
- LLM フォールバック（任意）
  - 品質判定で低品質と判断した場合、本文から OpenAI の LLM で再抽出し上書き
  - `OPENAI_API_KEY` をシステム環境変数で設定すると有効

## 検証スクリプト

- `scripts/validate_rules.py`: sources.yaml と rules.json の整合を検証（リンク抽出件数とサンプル表示）
- `scripts/analyze_ikoyo.py`: iko-yo.net のイベントリンク/詳細ヒントを簡易分析

## 出力例

- `extracted_results/Osaka/event_info_YYYYMMDD_HHMMSS.csv`
- `extracted_results/Hyogo/event_info_YYYYMMDD_HHMMSS.csv`

ヘッダー
```
event_title,event_date,location,description,page_url,extract_date,site_name
```

## 既知の注意点

- 住所・日付の表記揺れは正規化を強化中。サイトごとの差異が大きい場合はルールまたはLLMで補正
- サイト構造変化時は `config/rules.json` のメンテナンスが必要
- 大量アクセスとならないよう `concurrency` は 1 を初期値に設定

## ライセンス

Private / Internal

