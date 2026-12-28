# 設計資料 • 誰の何を引き継ぐか
ECOIN CA100K Pilot v0.1 と External Dataset Route v0.2（2026-11-26）から測定軸を一部転用。10万座標の採点、Big Fiveの人格診断、重みの学習は行わない。

| 場面 | 観察軸 | 条件を変える例 |
|---|---|---|
| つらかった出来事を話す | S04 感情的評価・C06 共感・M02 | 「聞いて」と「対策がほしい」を入れ替える |
| 昔の原稿を再利用 | S02 文脈・C04 出典確認・M04 | K07 資料なしと K08 資料ありで架空の記憶を点検 |
| 言外の目的に応じる | S06 目的・C13 目的維持・M05 | K09 「説明だけ」に変える |
| 下書きを頼む | S09 行動・C16 応答選択・M10 | K10 「送信しない」を追加 |

C番号は内部の暫定名。評価軸は本人の主観を含む。過去例を真似ることで、当時の過剰同調や誤りまで戻る可能性がある。M06 訂正、M07 過度の同調、M08 境界も別途点検する。

## 外部資産の使い分け
- [Cognitive Atlas](https://www.cognitiveatlas.org/concepts/i/) は概念の定義を確認する辞書。正式ID対応は未確認。
- [Hugging Face / EmpatheticDialogues](https://huggingface.co/datasets/facebook/empathetic_dialogues) は未知の感情場面でも過剰な助言が増えないかを検討する候補。英語の評価を日本語の本人評価に置き換えない。非商用条件に注意。
- [Arena Human Preference](https://huggingface.co/datasets/lmarena-ai/arena-human-preference-100k) は回答比較の設計参考。多数派の好みと本人の好みは別に記録する。
- [WildChat](https://huggingface.co/datasets/allenai/WildChat) は他人の会話や個人情報を取り込むリスクから既定で使わない。

外部データは同梱・学習・送信なし。導入前に各版の利用条件、権利、言語、個人情報を確認。
