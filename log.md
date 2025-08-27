2025-08-27: 初期セットアップ。doc/仕様書.md（SW限定の正式仕様）を作成。.serena を初期化し、.gitignore に .venv/ を追加。uv 管理前提で環境方針を明記。
2025-08-27: CSV 出力仕様を追加し、出力先を config/app.yaml の csv で設定可能にした。
2025-08-27: 実装開始: src/ モジュール（http, parsing, rules, cache, output）、CLI、config、requirements を作成。
2025-08-27: iko-yo.net を events リストURLへ更新、rules.json を events/\d+ 対応へ修正し再検証OK。
2025-08-27: 本番抽出を実行（--all, --force）。エリア別にCSV出力、Walkerplus/Hyogoを含め抽出。README を現状に合わせて更新。