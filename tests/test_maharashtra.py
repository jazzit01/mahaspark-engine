import maharashtra as mh
import bulletin


def test_places_are_found_in_marathi_inflections_without_the_word_maharashtra():
    for text in ("पुण्यात दोन गटांत हाणामारी", "नाशिकजवळ भीषण अपघात", "बीडमध्ये शेतकऱ्याची आत्महत्या", "गडचिरोलीत नक्षल चकमक",
                 "डोंबिवलीत इमारतीला आग", "समृद्धी महामार्गावर बस उलटली", "मंत्रालयात बैठक", "फडणवीस यांची घोषणा"):
        assert mh.has_place(text), text


def test_other_states_and_foreign_news_count_against_but_unknown_is_neutral():
    assert mh.maharashtra_score("दिल्लीत मोठा निर्णय") < 0
    assert mh.maharashtra_score("अमेरिकेत नवा करार") < 0
    assert mh.maharashtra_score("गावात दोन गटांत वाद") > 0  # no place: neutral, these feeds are Maharashtra's
    assert mh.maharashtra_score("लातूरमध्ये खून, पोलिसांनी आरोपीला अटक केली") > mh.maharashtra_score("गावात दोन गटांत वाद")


def test_a_local_crime_or_road_story_beats_foreign_news_for_the_lead():
    world = {"headline": "अमेरिकेत नवा व्यापार करार", "context": "चीनशी चर्चा", "category": "जग"}
    local = {"headline": "सोलापुरात रस्ता अपघातात तिघे ठार", "context": "पोलिसांनी गुन्हा नोंदवला", "category": "अपघात"}
    assert bulletin.lead_item([world, local]) is local
