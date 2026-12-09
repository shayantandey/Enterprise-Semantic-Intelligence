"""Open the sealed held-out test set, provided.   python unseal.py <key>

The facilitator gives out the key at the start of the capstone. The set is decrypted to eval/test_set.jsonl and the time
is recorded in results/unsealed.json, which the scorecard of lab 4 prints. Open it when your build is finished: from that
moment any change you make to the assistant could have been made with the questions in view, and your panel will ask."""
import base64, hashlib, json, sys
from datetime import datetime
from pathlib import Path
LAB = Path(__file__).resolve().parent

def main():
    if len(sys.argv) != 2:
        sys.exit("Usage: python unseal.py <key>      The facilitator gives out the key at the start of the capstone.")
    from cryptography.fernet import Fernet, InvalidToken
    from cryptography.hazmat.primitives import hashes
    from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC
    sealed = json.loads((LAB / "eval" / "test_set.sealed").read_text(encoding="utf-8"))
    kdf = PBKDF2HMAC(algorithm=hashes.SHA256(), length=32, salt=base64.b64decode(sealed["salt"]), iterations=sealed["iterations"])
    try:
        plain = Fernet(base64.urlsafe_b64encode(kdf.derive(sys.argv[1].strip().encode()))).decrypt(sealed["token"].encode())
    except InvalidToken:
        sys.exit("That key does not open the set. Check it with the facilitator: it has the form XXXX-XXXX-XXXX-XXXX, capitals and digits.")
    if hashlib.sha256(plain).hexdigest() != sealed["sha256_of_plain"]:
        sys.exit("The set opened and its checksum is wrong. Copy eval/test_set.sealed again from the original lab folder.")
    out = LAB / "eval" / "test_set.jsonl"; log = LAB / "results" / "unsealed.json"
    out.write_bytes(plain); log.parent.mkdir(exist_ok=True)
    first = not log.exists()
    if first:                                   # the first unsealing time is kept, however often the set is opened again
        log.write_text(json.dumps({"unsealed_at": datetime.now().isoformat(timespec="seconds")}) + "\n", encoding="utf-8")
    n = sum(1 for l in plain.decode().splitlines() if l.strip() and not l.startswith("#"))
    print(f"Unsealed: {n} questions in eval/test_set.jsonl" + ("." if first else ". It was already open; the first opening time is kept."))
    print("Do not edit the assistant from here on. Next: python cap4_heldout.py")

if __name__ == "__main__":
    main()
