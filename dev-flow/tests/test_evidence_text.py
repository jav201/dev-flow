"""R-H060-064 (text of a pass-named file): a failed run is found whatever the dress of the transcript, and its line number is the
number an editor shows (one plus the LF bytes before it).

Why it matters: transcripts come from terminals and CI: byte order marks where two files were joined, carriage returns of a
progress bar, colour codes, indentation, bytes of another code page, a very long line. A check that parses one clean form lets a
failed run pass by its dress. Each test writes one such dress and asserts the number printed; the controls of the requirement
(lines cut at LF alone, one byte order mark, trimming one end, a limit on the line) each fail one of them. The next-door cases
(U+200B stays, the three-word item) are the negatives that keep the check from finding what it should not.
"""
import evidence_support as sup

F = b"FAILED (failures=1)"


class Dress(sup.EvidenceRepo):
    """A failed-run line in each dress, found at the number an editor shows."""

    def at(self, data, n):
        self.only_failed({"green.txt": data}, "green.txt", n)

    def test_bytes_that_are_not_utf8_do_not_hide_a_later_status_line(self):
        """R-H060-064/1, example T-808: the file is read with replacement characters, not skipped."""
        self.at(b"\xff\xfe\n   " + F + b"   \n", 2)

    def test_a_second_transcript_with_its_own_byte_order_mark_is_found(self):
        """R-H060-064/2, example T-859: a mark after the start, a mark after a colour code, a mark after indentation."""
        self.at(b"Ran 1 test in 0.01s\n\nOK\n\xef\xbb\xbf" + F + b"\n", 4)
        self.at(b"\x1b[31m\xef\xbb\xbf" + F + b"\x1b[0m\n", 1)
        self.at(b"  \xef\xbb\xbf" + F + b"\n", 1)
        self.at(b"\xef\xbb\xbfFAILED (errors=1)\n", 1)

    def test_a_byte_order_mark_inside_the_word_is_removed_too(self):
        """R-H060-064/8, example T-860: every U+FEFF goes, so `FAI` + mark + `LED` is the status word."""
        self.at(b"FAI\xef\xbb\xbfLED (failures=1)\n", 1)

    def test_a_carriage_return_ends_a_line(self):
        """R-H060-064/3, example T-806: `step 1`, CR, `step 2`, CR, status, CR LF; the number is of the LF line, 1."""
        self.at(b"step 1\rstep 2\r" + F + b"\r\nOK\n", 1)
        self.at(b"step 1\r" + F + b"\n", 1)

    def test_the_line_number_counts_lf_bytes_alone(self):
        """R-H060-064/4: a CR is no line end for the number; `a CR b LF status` is on line 2 as `sed -n` shows it."""
        self.at(b"step 1\rstep 2\n" + F + b"\n", 2)
        self.at(b"a\rb\rc\rd\ne\n" + F + b"\n", 3)
        self.at(b"a\r\n" + F + b"\n", 2)

    def test_colour_codes_do_not_hide_a_summary_line(self):
        """R-H060-064/5, example T-807."""
        self.at(b"a\n\x1b[31m= 1 failed, 3 passed in 0.20s =\x1b[0m\n", 2)
        self.at(b"\x1b[1;31m" + F + b"\x1b[0m\n", 1)

    def test_white_space_at_both_ends_of_the_line_is_ignored(self):
        """R-H060-064/6: an indented status line and one with trailing spaces and tabs are found."""
        self.at(b"   " + F + b"\n", 1)
        self.at(F + b"   \t \n", 1)
        self.at(b" \t " + F + b" \t \n", 1)

    def test_a_line_of_100000_characters_is_read_whole(self):
        """R-H060-064/7, example T-809: `FAILED (` then 100000 letters then `)` is the status line."""
        self.at(b"FAILED (" + b"x" * 100000 + b")\n", 1)
        self.at(b"ok\n" + b"y" * 100001 + b"\n" + b"FAILED (" + b"x" * 100000 + b")\n", 3)

    def test_every_line_boundary_of_the_suite_check_cuts_a_line(self):
        """R-H060-064/9, example T-861: U+2028 and the other cuts of str.splitlines the suite check uses: VT, FF, FS, GS, RS,
        NEL and U+2029 each end a line, and the number stays that of the LF line."""
        cuts = {"U+000B": b"\x0b", "U+000C": b"\x0c", "U+001C": b"\x1c", "U+001D": b"\x1d", "U+001E": b"\x1e",
                "U+0085": b"\xc2\x85", "U+2028": b"\xe2\x80\xa8", "U+2029": b"\xe2\x80\xa9"}
        for name, cut in cuts.items():
            with self.subTest(name):
                self.at(b"ok\n" + b"step" + cut + F + b"\n", 2)

    def test_a_zero_width_space_is_not_removed_and_hides_the_status_word(self):
        """R-H060-064/10, example T-860: U+200B is no line end and no removed character, so the line is not a failed run."""
        self.clean({"green.txt": b"step\xe2\x80\x8b" + F + b"\n"}, pass_named=1)
        self.clean({"green.txt": b"\xe2\x80\x8b" + F + b"\n"}, pass_named=1)  # leading: a mutant that removes it finds the status

    def test_a_status_after_other_text_on_its_line_is_not_a_status_line(self):
        """The status line is the whole line: `step FAILED (failures=1)` and `case_x ... FAILED` pass (T-811)."""
        self.clean({"green.txt": b"step " + F + b"\ncase_x ... FAILED\nFAILED: see the log\n"}, pass_named=1)

    def test_the_first_failed_line_is_reported_with_every_dress_at_once(self):
        """One file, several dresses: the number is of the first (T-810 with the dresses of this requirement)."""
        data = b"\xef\xbb\xbfRan 1 test in 0.01s\r\n\r\nOK\r\n\x1b[31m\xef\xbb\xbf" + F + b"\x1b[0m\r\n" + F + b"\n"
        self.at(data, 4)
