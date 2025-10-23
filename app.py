import os
from flask import Flask, render_template, request, jsonify
from flask_sqlalchemy import SQLAlchemy
from web3 import Web3
import json

app = Flask(__name__)

# --- Database Configuration ---
app.config['SQLALCHEMY_DATABASE_URI'] = 'postgresql://postgres:XBmsyRJXIZxsJZlC@db.pilvtlnlplhlnkzyrbzq.supabase.co:5432/postgres'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
db = SQLAlchemy(app)

# --- Blockchain Configuration ---
GANACHE_URL = "http://127.0.0.1:7545"
web3 = Web3(Web3.HTTPProvider(GANACHE_URL))

if web3.is_connected():
    web3.eth.default_account = web3.eth.accounts[0]
else:
    print("Failed to connect to Ganache.")
    exit()

# --- Smart Contract Details ---
CONTRACT_ADDRESS = '0x06F523F12CF9C0Eaabc716f5E80Ee14a19F0Ec55'
CONTRACT_ABI = json.loads('''
[
  {"inputs":[],"name":"retrieve","outputs":[{"internalType":"uint256","name":"","type":"uint256"}],"stateMutability":"view","type":"function"},
  {"inputs":[{"internalType":"uint256","name":"num","type":"uint256"}],"name":"store","outputs":[],"stateMutability":"nonpayable","type":"function"}
]
''')

try:
    storage_contract = web3.eth.contract(address=CONTRACT_ADDRESS, abi=CONTRACT_ABI)
except Exception as e:
    print(f"Error loading contract: {e}")
    storage_contract = None

# --- Database Model ---
class Data(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    value = db.Column(db.String(100), nullable=False)
    tx_hash = db.Column(db.String(200), nullable=False)

# --- Routes ---
@app.route('/')
def index():
    return render_template('index.html')

@app.route('/store_value', methods=['POST'])
def store_value():
    data = request.get_json()
    value_to_store = data.get('value')

    if not value_to_store or not value_to_store.isdigit():
        return jsonify({"status": "error", "message": "Please provide a valid number."}), 400

    try:
        tx_hash = storage_contract.functions.store(int(value_to_store)).transact()
        receipt = web3.eth.wait_for_transaction_receipt(tx_hash)

        new_data = Data(value=value_to_store, tx_hash=receipt.transactionHash.hex())
        db.session.add(new_data)
        db.session.commit()

        return jsonify({"status": "success", "tx_hash": receipt.transactionHash.hex()})
    except Exception as e:
        db.session.rollback()
        return jsonify({"status": "error", "message": str(e)}), 500

@app.route('/get_latest_value', methods=['GET'])
def get_latest_value():
    try:
        blockchain_value = storage_contract.functions.retrieve().call()
        db_record = Data.query.order_by(Data.id.desc()).first()
        db_value = db_record.value if db_record else "N/A"
        return jsonify({"status": "success", "blockchain_value": blockchain_value, "db_value": db_value})
    except Exception as e:
        return jsonify({"status": "error", "message": str(e)}), 500

if __name__ == '__main__':
    with app.app_context():
        db.create_all()
    app.run(debug=True, host='0.0.0.0')