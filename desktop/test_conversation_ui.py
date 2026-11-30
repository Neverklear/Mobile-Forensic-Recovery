import unittest
from conversation_ui import (labels_from_manifest,reference,addresses,protocol,
                             sender,message_text,summarize_threads,preview,readable_report_parts)

class ConversationUiTests(unittest.TestCase):
    def test_contact_number_references(self):
        self.assertEqual(reference("+15550100200",{"5550100200":"Synthetic"}),
                         "Synthetic (+15550100200)")
        self.assertEqual(reference("insert-address-token",{}),"")
    def test_mms_discards_smil(self):
        r={"_entry":"mms/0/message.json","sub":"","_parts":[
            {"ct":"application/smil","text":"<smil>not a message</smil>"},
            {"ct":"text/plain","text":"Hi synthetic"}]}
        self.assertEqual(message_text(r),"Hi synthetic")
    def test_group_preview_sender(self):
        r={"_entry":"mms/0/message.json","date":"1700000000",
           "timestamp_unit":"seconds","msg_box":"1","_parts":[],
           "_addresses":[{"address":"+15550100000","type":"137"},
                         {"address":"+15550100001","type":"151"}]}
        self.assertEqual(sender(r)," +bad" if False else "+15550100000")
        self.assertIn("MMS",preview(r)[0])
        self.assertEqual(summarize_threads([r])[0][1],1)
    def test_external_rcs_source_label(self):
        r={"_entry":"external-rcs/0","source":"rcs_external_import",
           "thread_id":"rcs:a","address":"A","body":"<unsafe>",
           "direction_label":"Incoming","date":"1700000000000",
           "timestamp_unit":"milliseconds"}
        report="".join(readable_report_parts({"case_reference":"LAB-1"},[r],"f"*64,
            source_kind="external_rcs_interchange"))
        self.assertIn("third-party RCS",report)
        self.assertIn("&lt;unsafe&gt;",report)
        self.assertNotIn("<unsafe>",report)
    def test_manifest_labels_untrusted(self):
        self.assertEqual(labels_from_manifest({"contact_labels":{"123":"Saved"}}),{"123":"Saved"})
        self.assertEqual(labels_from_manifest({"contact_labels":{"123":2}}),{})
if __name__=="__main__":unittest.main()
