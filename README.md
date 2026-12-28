# switch_control_pico

## 動作の検証

1. pythonでプログラムを作成する
2. VSCodeからRaspbery pi picoに接続する
    - 「Pico Connected」になっていることを確認する
3. VSCodeのステータスバーの「Run」からプログラムを実施する
4. 「MicroPico: Upload current file to Pico」で書き込む

## PokeConの起動

ルートの`PokeCon.cmd`を実行すると、PokeCon専用のPython仮想環境を
`Poke-Controller-Modified-Extension/SerialController/.venv`に作成し、
必要なライブラリをインストールしてからGUIを起動します。
Python 3.12以上が必要です。仮想環境とライブラリはこのフォルダー内だけに保存され、
システム全体のPython環境にはインストールされません。

起動時にOBSの仮想カメラがオフの場合は、OBSを自動で起動して仮想カメラを開始します。
OBSが仮想カメラをオフにしたまま起動中の場合だけは、OBSで「仮想カメラ開始」を押してください。

## スマホからの操作

PokeConの起動中は、スマホのブラウザからショートカットに登録したコマンドを開始・停止できます。
Switchの画面とログも確認できます。

1. PokeConを起動する。Windowsファイアウォールの確認が出たら、使用中のネットワークを許可する
2. 「メニュー > コマンド > スマホから操作」を開き、QRコードをスマホで読み取る
3. 開始したいコマンドのボタンを押す

「プロコン→PokeCon 切り替え」のボタンは、ショートカットに登録しなくても表示されます。
実行するとPokeConをコントローラーとして登録し、SwitchのHOME画面で終了します。

QRコードのURLには操作用のトークンが含まれるため、他人に見せないでください。
トークンを変更するには`profiles/<プロファイル名>/remote_token.txt`を削除して再起動します。
通信は暗号化されないため、ルーターのポート開放は行わず、外出先からはTailscaleなどのVPNで接続してください。

### PCの電源オンからスマホだけで操作する

スマホ操作の入口`E:\dev\phone_hub`を使います。入口で「PokeCon」を選ぶとランチャー(`Launcher.py`)が起動し、
開いたページの「PokeConを起動」でPokeConを起動できます。準備とWoLでの使い方はphone_hubのREADMEを参照してください。

事前に`PokeCon.cmd`を一度実行し、仮想環境を作成しておく必要があります。
