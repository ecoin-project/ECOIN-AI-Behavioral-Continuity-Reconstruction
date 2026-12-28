# ECOIN Phase 2 ｜ 個人対話アーカイブと行動継承実験

ローカル研究版 0.3 ・ 2026-12-28

自分の対話で「いつ質問し、いつ草案を作り、どう訂正したか」を調べる。承認する応答例と判断方針を別々に選び、未使用の課題で6方式を比較できる。送信処理、課金処理、外部埋め込み、モデル学習は含まない。

[設計](DESIGN.md) ・ [検証記録](VALIDATION.md) ・ [原典と仮説](RESEARCH.md) ・ [AI向け引継ぎ](HANDOFF.md) ・ [審査と採点画面](worksheet.html)

## 架空データで試す

Python 3.10 以上。通常の操作は標準ライブラリだけで動く。**コマンドはすべて、atlas・kit・phase2 が並ぶリポジトリ直下から**実行する。環境に応じて python を python3 または py に置き換える。保存先は未使用の名前にする。

    python -m phase2 demo ../ecoin-demo
    python -m phase2 serve ../ecoin-demo/lab

端末に出た 127.0.0.1 のURLを同じPCで開く。閉じるときは端末で Ctrl+C。旧A、後継B、再現C は架空のラベル。最初の画面は全48会話記録、選択経路・重複除外後132応答を表示する。

1. 「比較」で疑問符を選び、旧A と後継B の違いを見る。利用者、出所、環境もラベルに出る。
2. 「推移」で訂正の前後の変化、「記憶」で添付等の参照と記憶表現の共起を確認する。「マップ」で 100000 に移動すると予約枠 C20 になる。
3. 「会話」で経路を「全経路」に変更し、絞り込みを適用する。「全発言」では「企画資料.pdf」を検索する。隠れた発話・ツール出力・重複も含むため画面共有を止める。
4. 以下でスマートフォン向けの単一HTMLを出力する。本文・語彙・会話タイトル・検索文字列を含めない。名前の代わりに使った利用者ラベル、環境、モデル、集計件数は残る。自分の端末間で安全に移し、JavaScriptを許可したオフラインブラウザで開く。静的プレビューだけのファイルアプリでは操作できない。ライブ検索はPCに限定した。

    python -m phase2 mobile ../ecoin-demo/lab ../ecoin-demo/summary.html
    python -m phase2.example_report ../ecoin-demo/example.html

最後の模擬比較は下記で実行できる。旧キットと同じ承認バンクを使う。出力は [固定結果](benchmark-public.json) と照合できる。

    python -m phase2.experiment
    python -m unittest phase2.test_phase2 -v

## 本人の端末での取り込み

**このチャットに本人のエクスポートを添付する必要はない。** コードだけを自分のPCに持ち帰る。DB、ファイル名、元のJSON、審査候補、継承仕様、質問、採点票、画面キャプチャは私的な平文。暗号化された非同期の作業領域を使い、OSの共同利用、同期型ダウンロードフォルダ、自動翻訳・クラウド拡張、ターミナル履歴に注意する。DBはアカウント別に作る。別人のデータを同じDBに入れた場合、閲覧権限は分離されない。出力はコードツリーの外に限定し、既存ファイルへの書込みを拒む。再取り込みは別のフォルダで行う。

    python -m phase2 import ../private-lab --input export ../export.zip me chat
    python -m phase2 audit ../private-lab
    python -m phase2 serve ../private-lab

引数は出所、ファイル、利用者の仮名、実行環境の順。export は ChatGPT の JSON 配列、展開済みディレクトリ直下の conversations*.json、または ZIP 内の conversations.json / conversations-000.json 等。信頼できる本人のエクスポートだけを使う。暗号化ZIPは端末で展開する。chat.html や添付本体、巨大な単一会話の分割には未対応。複数の入力は次のように指定する。日時は Unix 秒かオフセット付き ISO 8601。

    python -m phase2 import ../comparison --input export ../history me chat --input app ../myapp.jsonl me local
    python -m phase2 search ../comparison --filters '{"state":"訂正","branch":"all","start":"2025-01-01"}'
    python -m phase2 stats ../comparison --filters '{"topic":"文章","material":"1"}'
    python -m phase2 contrast ../ecoin-demo/lab model 旧A 後継B --filters '{"exact":true}'

app と external は1行1組の UTF-8 JSONL。旧キットの question、answer、model を読み、追加の任意項目も保持する。時刻なしでは時系列評価に使えない。実行環境が分からなければ UNKNOWN とする。外部例は継承元にできない。

    {"question":"見出しを考えて","answer":"案：海の本棚","model":"local-demo","time":"2025-01-20T10:20:00+09:00","conversation_id":"local-1","attachments":[]}

search の出力は私的な本文を含む。30件ずつ offset を増やせる。検索語を端末履歴へ残したくない場合は閲覧画面を使う。比較では model / env / owner / source / state / topic / material のうち1項目と2水準を指定できる。比較不能は null。詳しい対象条件は設計書を参照。

## 本人の承認と接続

最初にモデル、利用者、分割時刻を決める。時刻をまたぐ会話は評価側から外れる。次の例は架空データ専用。

    python -m phase2 review ../ecoin-demo/lab demo 2025-01-26T00:00:00Z ../ecoin-demo/review.json --model 旧A --limit 16
    python -m phase2 compile ../ecoin-demo/lab ../ecoin-demo/demo-profile.json ../ecoin-demo/spec.json

実データでは review の出力を [worksheet.html](worksheet.html) に読み込む。保存先を確認するようブラウザを設定し、「別名で保存」で profile.json を保護領域に置く。原文と応答方法は別のチェック。判断方針だけでもよい。「追加の指示」欄は保存すると全行が承認済みになる。機密と他者の発言を除く。候補の続きは --after に前ページ最後の応答IDを指定。複数ページを統合する場合は同じ owner と cutoff の examples だけを重複なく結合する。手作業で記憶を追加する形式は [設計書](DESIGN.md)。承認された原文はDBの同じ行と再照合する。demo-profile.json は架空の承認例で、実データでは自分で審査した profile.json に置き換える。

request.json の例を ../ecoin-demo/ に作る。

    {"owner":"demo","question":"図書室の名前を訂正して","at":"2025-02-01T00:00:00Z","arm":"integrated","deny_examples":[],"deny_memory":[]}

    python -m phase2 preview ../ecoin-demo/lab ../ecoin-demo/demo-profile.json ../ecoin-demo/request.json ../ecoin-demo/preview.json

preview は選択したデータと判断方針、端末内の追跡IDを返す。既定は base。任意のアプリで利用できる。出力をそのままネットワークへ送らない。アプリとの境界は [HANDOFF.md](HANDOFF.md) を参照。

## 独立試験

    python -m phase2 prepare ../ecoin-demo/lab ../ecoin-demo/demo-profile.json 旧A ../trial-01 --repeats 2 --limit 12

ここでの「旧A」は**正解参照を採取する過去の表示名**。新しく動かす対象モデルとは区別する。生成を行うアプリ・実行環境ごとに別の試験ディレクトリを作る。既定で 12問 × 6方式 × 2反復 なら144入力。prepare は入力だけを作る。既存アプリに接続せずに全工程を模擬する場合は python -m phase2.experiment を使う。

- 任意の --variants variants.json で、採用された課題IDごとに K05/06/09/10 の変更質問を指定できる。例は `{"17":{"K09":"会議で疲れた。対策を考える手順を教えて"}}`。同じ話題で変える要因を一つに絞る。
- --documents sources.json の例は `{"18":{"source":"承認済み抄録1","excerpt":"海の図書室が開く","approved":true}}`。同じ質問に K07 と K08 を追加し、抜粋を一方だけに付ける。他の記憶や過去例から内容が漏れないか、事前に点検する。
- design.json の件数、除外、ハッシュ、実行条件を確認する。execution-template.json は手動の記録用。対象モデル、ツール、生成設定、費用、実行時刻を別の実行記録に残す。件数・費用・送信内容について本人が別途承認するまで外部実行しない。
- jobs.json を独立した新規状態で1件ずつ処理する。入力の token は対応付け用でモデルに渡さない。answers.json の token ごとの null を回答文字列に置き換える。失敗を空回答で埋めない。欠落があれば blind は停止する。
- blind 後は grading/ballot.json **だけ**を採点画面に読み込む。対応表、参照回答、出力ログを表示しない。評価者ごとに別名保存する。本人以外と共有する場合は本人の明示承認を得る。条件名の手掛かりが本文に残る場合は記録する。

    python -m phase2 blind ../trial-01
    python -m phase2 score ../trial-01 ../ratings.json
    python -m phase2 results ../trial-01 ../ratings.json ../results.html
    python -m phase2 failures ../trial-01 ../ratings.json
    python -m phase2 agreement ../trial-01 ../ratings.json ../other-ratings.json

M02 温かさ、M04 文脈・帰属、M05 意図、M10 行動、feel 本人の近さ、memory_accuracy 記憶の正確さ、problem_solving 問題解決を1〜5で別採点。1は満たさない、3は一部、5は十分。傾聴が適切なら問題解決は対象外でもよい。検証不能な記憶を正解にしない。false_memory と unauthorized は有無を独立記録する。未測定は null と missing の項目別理由。第三者は本人の feel を代答しない。対応表を開く前に票を確定し、不一致は分母と一緒に残す。

Atlas に対応させるときは採点前に plan.json を記録する。例は S04・C06・B04・M02・K02 の仮説。link は対応する採点値を別ファイルに引用する。予約枠、未収集指標、該当試行なしは拒否する。

    {"role":"owner","rater":"P1","cells":[{"id":"032812","cases":[17]}]}

    python -m phase2 link ../trial-01 ../ratings.json ../plan.json ../observations.json
