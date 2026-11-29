"""Offline verification summary; no message text, labels, or addresses printed."""
import argparse
import json
import re
import sys
from viewer import verify

def summarize(path,expected=None):
    if expected is not None and not re.fullmatch(r"[0-9a-fA-F]{64}",expected):
        raise ValueError("Invalid expected digest")
    manifest,records,digest=verify(path,expected)
    return {"archive_sha256":digest,"internal_entry_hashes_verified":True,
            "external_digest_matched":expected is not None,
            "records":len(records),"sms_count":manifest["sms_count"],
            "mms_count":manifest["mms_count"],"part_count":manifest["part_count"],
            "address_count":manifest["address_count"],
            "completeness_established":False}

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive")
    parser.add_argument("--sha256")
    args=parser.parse_args()
    try:
        print(json.dumps(summarize(args.archive,args.sha256),indent=2))
    except Exception as exc:
        print("Verification failed: "+type(exc).__name__,file=sys.stderr)
        return 2
    return 0

if __name__=="__main__":
    sys.exit(main())
