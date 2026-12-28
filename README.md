# ECOIN — AI Behavioral Continuity & Reconstruction

モデルを変えたとき、以前のAIがどんな場面で話を聞き、どんな場面で作業を進めてくれたか。自分の会話履歴から確かめ、残したい応答の特徴を選ぶための研究用ツールです。

**公開試作版 0.2 • 2026-12-28**　本人の会話を公開せずに試せます。モデルの復元、感情の存在、特定モデルの優位性は実証していません。

## どこから始めるか
- [Phase 2 v0.3・個人対話アーカイブ／行動継承エンジン](phase2/README.md) ・ [架空データの体験版](phase2/demo.html) ・ [統合・検証記録](phase2/INTEGRATION.md) ・ [開発担当AIへの引継ぎ](phase2/HANDOFF.md)
- [協働の変化をたどる3D Cube v0.4](atlas/CUBE.md) ・ [単体HTML](atlas/cube.html)　本人の希望、役割の要件、実際の応答を3時点で比較。
- [追加試作 v0.3・履歴なしで始める設定と送信前検査](kit/continuity_review/README.md) ・ [既存アプリの開発担当AIへ](kit/continuity_review/HANDOFF.md)
- [研究本文・全16章](research/pilot-2026-12/README.md) ・ [過去の実験と失敗例](research/pilot-2026-12/experiments.md) ・ [集計CSV](research/pilot-2026-12/results.csv) ・ [AIへの引継ぎ](research/pilot-2026-12/handoff.md)
- 背景を読む → [研究の経緯と再利用](docs/history.md) ・ [比較手順](docs/protocol.md)
- 設計を試す → リポジトリをダウンロードして [viewer.html](atlas/viewer.html) をブラウザで開く。10万座標を番号と5軸の両方向から探索できます。
- レポートを書く → [10枚のCSV](sheets) の01〜05は旧版の軸、06は手動コマンド、07は再利用表、08〜10は架空テスト・空の採点票・拡張項目です。
- 開発担当AIに渡す → [引継ぎ指示](kit/START_AI.md) と [利用手順](kit/README.md)。コードだけを渡し、個人のエクスポートやキーは渡さないでください。

## 端末で試す
Python 3.10以上、標準ライブラリのみ。展開したフォルダで実行します。

    python3 kit/smoke.py
    python3 atlas/build.py ../empty-atlas
    python3 kit/explorer.py --export ../my-history/conversations*.json

2行目は未使用の保存先に空の10万座標をSQLiteとCSVで作り、全行を照合します。3行目の入力は本人の端末の展開済みJSON配列です。分割ファイルは一つずつ読み、抽出した対をメモリに保持します。大きな履歴はまず1ファイルで試してください。

## 自分の履歴と再現アプリを比べる
    python3 kit/explorer.py --export ../my-history/conversations*.json --app ../app.jsonl --match "相談"

アプリのログは次の形式で1行1組。外部データも利用条件を確認し、同じ形式で --external に渡せます。例は架空です。

    {"question":"相談を聞いて","answer":"どこから話そうか？","model":"demo-A"}

回答単位の model_slug をそのまま使い、欠損は UNKNOWN。出所と表示名ごとに件数、文字数中央値、疑問符・見出し・箇条書きの出現率を表示します。--model で完全一致、--match で質問の部分一致、--examples 2 で各群の冒頭2例を端末に表示します。画面共有時には例を表示しないでください。出力を公開しないでください。

選択中の分岐のテキスト対が対象です。添付やツールの結果は取り込みません。会話IDの重複は先着順です。モデル名は実行証明にならず、疑問符は確認質問以外にも使われます。時期、話題、資料の有無による差が混ざります。場面の自動分類と本人らしさの自動判定は未実装です。

## 保存と更新
私的な原本・評価結果はリポジトリ外で保管してください。GitHubには再構成した設計、コード、空の様式、架空例、個別の発言を除いた実験集計と考察だけを置きます。実際の会話・画像・元のデータベースをIssueやPRにも添付しないでください。更新時は変更理由、元の版、検証結果、未確認点を記録し、過去の版はコミットで参照します。

- 2026-11-26　CA100K Pilot v0.1。5軸の観測位置と対話比較の設計。
- 2026-12-28　Continuity Kit v0.1。3条件の比較準備と手動評価。
- 2026-12-28　公開版 v0.2。対話抜粋を含まないViewer・座標生成器・出所別集計を追加。
