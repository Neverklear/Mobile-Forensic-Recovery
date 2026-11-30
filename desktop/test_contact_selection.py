import unittest
from contact_selection import contact_index,matching_contacts,selected_contact_threads

class ContactSelectionTests(unittest.TestCase):
    def setUp(self):
        self.catalog={"conversations":[
            {"thread_id":"11","participants":[{"name":"A1. ICE Wife Megan","address":"+15550000001"}]},
            {"thread_id":"12","participants":[{"name":"A1. ICE Wife Megan","address":"+15550000001"},
                                                {"name":"Chris Bodnar","address":"+15550000002"}]},
            {"thread_id":"13","participants":[{"name":"Chris Bodnar","address":"+15550000002"}]},
            {"thread_id":"14","participants":[{"name":"Chris Bodnar","address":"+15550000003"}]},
            {"thread_id":"15","participants":[{"name":None,"address":"+15550000004"}]},
        ]}
        self.index=contact_index(self.catalog)

    def test_saved_contact_search_and_select(self):
        wife=matching_contacts(self.index,"ice wife")
        self.assertEqual(len(wife),1)
        i=self.index.index(wife[0])
        self.assertEqual(selected_contact_threads(self.index,[i]),(["11","12"],["12"]))

    def test_different_numbers_same_name_are_distinct(self):
        matches=matching_contacts(self.index,"Chris Bodnar")
        self.assertEqual(len(matches),2)
        self.assertNotEqual(matches[0]["address"],matches[1]["address"])
        a,b=[self.index.index(m) for m in matches]
        self.assertEqual(selected_contact_threads(self.index,[a,b])[0],["12","13","14"])

    def test_unsaved_number_is_searchable(self):
        rows=matching_contacts(self.index,"000004")
        self.assertEqual(len(rows),1)
        self.assertEqual(rows[0]["name"],"(unsaved number)")

    def test_scope_limit_and_invalid_indices(self):
        with self.assertRaises(ValueError):selected_contact_threads(self.index,[])
        with self.assertRaises(ValueError):selected_contact_threads(self.index,[999])
        with self.assertRaises(ValueError):selected_contact_threads(self.index,[0],limit=0)

    def test_duplicate_participants_do_not_duplicate_thread(self):
        self.catalog["conversations"].append({"thread_id":"16","participants":[
            {"name":"A1. ICE Wife Megan","address":"+15550000001"},
            {"name":"A1. ICE Wife Megan","address":"+15550000001"}]})
        entries=matching_contacts(contact_index(self.catalog),"ice wife")
        self.assertEqual(len(entries),1)
        self.assertEqual(entries[0]["threads"],{"11","12","16"})
        self.assertNotIn("16",entries[0]["group_threads"])

if __name__=="__main__":unittest.main()
