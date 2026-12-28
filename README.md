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