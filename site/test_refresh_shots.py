#!/usr/bin/env python3
"""Tests of how refresh_shots.py picks the address a test Pi answers on.

    python3 -m unittest site/test_refresh_shots.py
"""

import socket
import unittest

import refresh_shots

#: The loopback address the tests listen on and connect to.
LOOPBACK = "127.0.0.1"


def candidate(port):
    """What socket.getaddrinfo answers for LOOPBACK and PORT, one entry."""
    return socket.getaddrinfo(LOOPBACK, port, socket.AF_INET, socket.SOCK_STREAM)[0]


class AnsweringAddressTest(unittest.TestCase):
    def setUp(self):
        self.listening = socket.socket()
        self.listening.bind((LOOPBACK, 0))
        self.listening.listen()
        self.open_port = self.listening.getsockname()[1]
        closed = socket.socket()
        closed.bind((LOOPBACK, 0))
        self.closed_port = closed.getsockname()[1]
        closed.close()

    def tearDown(self):
        self.listening.close()

    def test_the_first_address_that_takes_a_connection_is_chosen(self):
        address, reasons = refresh_shots.answering_address([candidate(self.closed_port), candidate(self.open_port)])
        self.assertEqual(address, LOOPBACK)
        self.assertEqual(reasons, [])

    def test_no_address_that_answers_gives_why_each_failed(self):
        address, reasons = refresh_shots.answering_address([candidate(self.closed_port)])
        self.assertIsNone(address)
        self.assertEqual(len(reasons), 1)
        self.assertTrue(reasons[0].startswith(LOOPBACK + ": "))


class AdminTest(unittest.TestCase):
    def test_an_ipv6_address_stands_in_brackets(self):
        version = refresh_shots.Version(default_host="::1")
        original = refresh_shots.answering_address
        refresh_shots.answering_address = lambda candidates: ("::1", [])
        try:
            self.assertEqual(refresh_shots.admin(version), (f"http://[::1]:{refresh_shots.ADMIN_PORT}/", []))
        finally:
            refresh_shots.answering_address = original

    def test_a_name_that_does_not_resolve_says_so(self):
        url, reasons = refresh_shots.admin(refresh_shots.Version(default_host="no-such-pi.invalid"))
        self.assertIsNone(url)
        self.assertTrue(reasons[0].startswith("no-such-pi.invalid: "))


if __name__ == "__main__":
    unittest.main()
