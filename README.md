# オハイオ・近隣州 日本人コミュニティ＆イベント

オハイオ州と近隣州（IN / MI / KY / PA / WV）の日本人コミュニティ、日米交流団体と、日本関連・一般の展示会やイベントを掲載する静的Webサイトです。

## 公開方法（GitHub Pages）

1. このフォルダの中身を、GitHubの公開リポジトリのルートに置きます。
2. GitHubのリポジトリで **Settings → Pages** を開きます。
3. **Build and deployment** の Source を **Deploy from a branch** にします。
4. Branch を `main`、フォルダを `/ (root)` にして保存します。
5. 数分後、`https://<GitHubユーザー名>.github.io/<リポジトリ名>/` で公開されます。

GitHub Pagesは、公開リポジトリであればGitHub Freeで利用できます。独自ドメインは不要です。

## 毎日自動更新

`.github/workflows/daily-update.yml` が毎日13:17 UTC（東部時間で朝8時台／夏時間は9時台）に実行されます。

処理内容：

- `data/sources.json` に登録した団体・会場の公式ページを確認します。
- JSON-LDのEvent情報、iCalendar、日付付きイベントリンクを抽出します。
- 州ごとにGoogle News RSS検索を行い、日本関連・一般イベントの可能性がある新着情報を「新着候補」として掲載します。
- 終了したイベントを除き、重複を取り除いて `data/events.json`、`data/news.json`、`data/status.json` を更新します。
- 変更があれば自動でコミットされ、GitHub Pagesへ反映されます。

手動で今すぐ更新したい場合は、GitHubの **Actions → Daily event update → Run workflow** を実行してください。

## データの編集

- 団体一覧：`data/organizations.json`
- 確実に載せたいイベント：`data/manual-events.json`
- 自動確認する公式ページと検索条件：`data/sources.json`
- 自動生成されるため通常は手で編集しないもの：`data/events.json`、`data/news.json`、`data/status.json`

## 注意

- 自動取得は公式ページの作りや検索結果に左右されます。すべてのイベントを漏れなく拾える保証はありません。
- 「新着候補」は開催が確定していない情報も含みます。サイト上でもその旨を表示しています。
- 重要なイベントは `data/manual-events.json` に公式URL付きで追加すると確実に掲載できます。
- 公開リポジトリでは、長期間まったく活動がないとGitHubの定期実行が自動停止する場合があります。このサイトは毎日 `data/status.json` の最終確認時刻を更新してコミットするため、通常は活動が継続します。
