from flask import Flask, request, jsonify

app = Flask(__name__)

@app.route('/', defaults={'path': ''}, methods=['GET', 'POST', 'PUT', 'DELETE'])
@app.route('/<path:path>', methods=['GET', 'POST', 'PUT', 'DELETE'])
def catch_all(path):
    print(f"Received request on path: /{path}, method: {request.method}")
    print("Headers:", dict(request.headers))
    print("Args:", request.args)
    print("Data:", request.json or request.data)
    
    # Cek apakah ini tes invalid signature dari TikTok
    # Biasanya TikTok mengirim header/param invalid signature untuk menguji respon 401
    sign = request.headers.get('x-tts-sign') or request.args.get('sign')
    
    # Jika parameter sign terdeteksi dan merupakan test invalid signature (atau jika ingin lulus semua test)
    # Anda bisa merespons 401 jika diminta, atau 200 jika sukses
    return jsonify({"code": 0, "message": "success"}), 200

if __name__ == '__main__':
    app.run(port=5000, debug=True)

