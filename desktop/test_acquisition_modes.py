import unittest
from acquisition_modes import acquisition_plan
from usb_bridge import options


def sample_catalog(n=3):
    return {"conversations":[{"thread_id":str(i+1)} for i in range(n)]}


class AcquisitionModeTests(unittest.TestCase):
    def test_all_mode_has_no_thread_subset_even_above_old_50_limit(self):
        plan=acquisition_plan("all",sample_catalog(72),{"2"})
        self.assertEqual(plan,{"all_threads":True,"threads":None,"count":72})
        payload=options(days=30,case="CASE-7",threads=plan["threads"],
                        all_threads=plan["all_threads"])
        self.assertTrue(payload["all_threads"])
        self.assertEqual(payload["threads"],[])
        self.assertEqual(payload["days"],30)

    def test_contact_mode_only_matching_selected_ids(self):
        plan=acquisition_plan("contact",sample_catalog(),{"3","1"})
        self.assertEqual(plan,{"all_threads":False,"threads":["1","3"],"count":2})
        payload=options(days=0,start_ms=1790000000000,end_ms=1790000001000,
                        case="CASE-7",threads=plan["threads"],
                        all_threads=plan["all_threads"])
        self.assertEqual(payload["threads"],["1","3"])
        self.assertFalse(payload["all_threads"])
        self.assertEqual(payload["start_ms"],1790000000000)

    def test_contact_excludes_unchecked_threads_with_no_all_fallback(self):
        catalog=sample_catalog(10)
        checked={"1","7"}
        plan=acquisition_plan("contact",catalog,checked)
        self.assertEqual(plan["threads"],["1","7"])
        self.assertFalse(plan["all_threads"])
        payload=options(case="CASE-ONE",contact_id="42",threads=plan["threads"],
                        all_threads=plan["all_threads"])
        self.assertEqual(payload["contact_id"],"42")
        self.assertEqual(payload["threads"],["1","7"])
        self.assertFalse(payload["all_threads"])
        # All excluded must fail; no conversion to all device conversations.
        with self.assertRaisesRegex(ValueError,"Choose a contact"):
            acquisition_plan("contact",catalog,set())

    def test_manual_mode_behaves_like_existing_selection(self):
        self.assertEqual(acquisition_plan("manual",sample_catalog(),{"2"})["threads"],["2"])

    def test_empty_contact_never_falls_back_to_all(self):
        with self.assertRaisesRegex(ValueError,"Choose a contact"):
            acquisition_plan("contact",sample_catalog(),[])

    def test_invalid_selected_thread_never_falls_back_to_all(self):
        with self.assertRaisesRegex(ValueError,"refresh"):
            acquisition_plan("contact",sample_catalog(),{"77"})

    def test_no_catalog_never_initiates_full_acquisition(self):
        with self.assertRaisesRegex(ValueError,"No accessible conversations"):
            acquisition_plan("all",sample_catalog(0),set())

    def test_selected_mode_still_caps_at_fifty(self):
        with self.assertRaisesRegex(ValueError,"50"):
            acquisition_plan("manual",sample_catalog(55),
                             {str(i+1) for i in range(51)})

    def test_all_flag_requires_explicit_bool_and_no_selected_ids(self):
        with self.assertRaises(ValueError):
            options(all_threads=True,threads=["2"])
        with self.assertRaises(ValueError):
            options(all_threads="true")
        with self.assertRaises(ValueError):
            options(threads=[])

if __name__=="__main__":
    unittest.main()
