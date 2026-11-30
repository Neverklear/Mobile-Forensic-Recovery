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
        self.assertEqual(selected_contact_threads(self.index,[i]),(["11","12"],[]))

    def test_two_observed_addresses_do_not_prove_group_chat(self):
        # A one-to-one MMS thread commonly includes the handset's own number.
        self.assertEqual(self.index[self.index.index(
            matching_contacts(self.index,"ice wife")[0])]["group_threads"],set())

    def test_group_is_only_labeled_when_source_confirms_it(self):
        self.catalog["conversations"][1]["group_conversation_confirmed"]=True
        index=contact_index(self.catalog)
        wife=matching_contacts(index,"ice wife")[0]
        self.assertEqual(wife["group_threads"],{"12"})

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

    def test_conflicting_names_for_one_number_are_not_duplicate_contacts(self):
        self.catalog["conversations"].append({"thread_id":"17","participants":[
            {"name":"Alternate saved label","address":"+15550000001"}]})
        rows=contact_index(self.catalog)
        number=[r for r in rows if r["address"]=="+15550000001"]
        self.assertEqual(len(number),1)
        self.assertIn("Conflicting",number[0]["name"])
        self.assertEqual(number[0]["threads"],{"11","12","17"})
        self.assertEqual(len(matching_contacts(rows,"Alternate saved label")),1)
        self.assertEqual(len(matching_contacts(rows,"A1. ICE Wife Megan")),1)

    def test_duplicate_thread_ids_and_no_recipient_do_not_overcollect(self):
        self.catalog["conversations"].append({"thread_id":"11","participants":[
            {"name":"A1. ICE Wife Megan","address":"+15550000001"}]})
        self.catalog["conversations"].append({"thread_id":"16","participants":[]})
        rows=contact_index(self.catalog)
        wife=matching_contacts(rows,"ice wife")
        self.assertEqual(len(wife),1)
        self.assertEqual(selected_contact_threads(rows,[rows.index(wife[0])]),
                         (["11","12"],["12"]))

    def test_limit_applies_to_unique_conversations(self):
        entries=[{"thread_id":str(i),"participants":[
            {"name":"Synthetic","address":"+15550000001"}]}
            for i in range(1,52)]
        rows=contact_index({"conversations":entries})
        with self.assertRaisesRegex(ValueError,"maximum is 50"):
            selected_contact_threads(rows,[0])
        self.assertEqual(len(selected_contact_threads(rows,[0],limit=51)[0]),51)

    def test_duplicate_participants_do_not_duplicate_thread(self):
        self.catalog["conversations"].append({"thread_id":"16","participants":[
            {"name":"A1. ICE Wife Megan","address":"+15550000001"},
            {"name":"A1. ICE Wife Megan","address":"+15550000001"}]})
        entries=matching_contacts(contact_index(self.catalog),"ice wife")
        self.assertEqual(len(entries),1)
        self.assertEqual(entries[0]["threads"],{"11","12","16"})
        self.assertNotIn("16",entries[0]["group_threads"])

if __name__=="__main__":unittest.main()
