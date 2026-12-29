import data_store as ds

TEACHERS = {
 "Associate Professor": "Dr. Tauqir Ahmed|Dr. Amjad Farooq|Dr. Syed Khaldoon Khurshid|Dr. Amna Zafar",
 "Assistant Professor": "Dr. Talha Waheed|Dr. Ayesha Altaf|Dr. Hamra Afzaal|Dr. Maimoona Salam|Dr. Aatif Hussain Warraich|Dr. Samyan Qayyum Wahla|Dr. Maida Shahid|Dr. Abqa Javed",
 "Lecturer": "Mr. Nazeef Ul Haq|Mr. Waqas Ali|Syed Tehseen ul Hassan Shah|Mr. M. Laeeq uz Zaman Khan Niazi|Ms. Aliya Farooq|Ms. Tazeem Haider|Ms. Rimsha Afzal|Dr. Rabeeya Saleem|Ms. Fiza Khalid|Ms. Areej Mehboob",
 "Teaching Fellow": "Ms. Maha Jamil|Mr. Ashir Kamal|Mr. Moazam Ali|Mr. Muzaffar Ali Khan|Ms. Nimra Akram|Ms. Hafsa Nadeem|Syeda Anum Zafar|Ms. Laraib Nawaz|Ms. Nimra|Ms. Areej Ghazanfar|Ms. Ayesha Perveen|Ms. Areej Manzoor|Ms. Manal Iftikhar|Mr. Sultan Yousuf",
 "Teaching Assistant": "Mr. Muhammad Waleed Sarwar|Ms. Sawera Naz|Mr. Muhammad Mudassar|Ms. Alisha Tariq|Mr. Hasnat Ijaz|Ms. Mahnoor Imran",
}
# day of January 2027: time and blocked teachers (unique parts of their names)
SLOTS = {
 11: "09:00-10:30 Khaldoon,Ashir,Tehseen,Nazeef,Samyan;11:00-12:30 Tazeem,Aatif,Moazam,Laeeq,Maida,Waqas",
 12: "09:00-10:30 Samyan,Ayesha Altaf,Hamra,Tauqir,Maimoona;11:00-12:30 Amjad,Rimsha,Abqa",
 13: "09:00-10:30 Ayesha Perveen,Anum,Amna,Muzaffar,Ayesha Altaf,Fiza;11:00-12:30 Laraib,Muzaffar,Rabeeya,Maimoona,Waqas,Fiza",
 14: "08:30-10:00 Alisha,Khaldoon,Talha;10:30-12:00;12:30-14:00;14:15-15:45",
 15: "08:00-09:30 Aliya,Areej Mehboob;09:45-11:15;11:30-13:00 Ashir;14:00-15:30",
 18: "08:30-10:00 Talha,Rabeeya;10:30-12:00;12:30-14:00;14:15-15:45",
 19: "09:00-10:30 Rimsha;11:00-12:00",
 20: "09:00-10:30;09:00-10:00;11:00-12:00;13:00-14:00",
 21: "09:00-10:30 Amna",
}

def seed():
    ds.clear_all()
    for role, names in TEACHERS.items():
        for name in names.split("|"):
            ds.add_teacher(name, role)
    for day, spec in SLOTS.items():
        for part in spec.split(";"):
            times, _, blocked = part.partition(" ")
            ids = []
            for key in filter(None, blocked.split(",")):
                [match] = [i for i, t in ds.state["teachers"].items() if key in t["name"]]
                ids.append(match)
            start, end = times.split("-")
            sid = ds.new_id("slot")
            ds.state["slots"][sid] = {"id": sid, "date": f"2027-01-{day:02d}", "start": start,
                                    "end": end, "rooms_needed": 12, "blocked_teacher_ids": ids}
    ds.renumber_slots()
