import unittest
from unittest.mock import Mock

from main import MidiStreamDecoder, Serial2Midi


class MidiStreamTests(unittest.TestCase):
    def setUp(self):
        self.decoder = MidiStreamDecoder()

    def test_transport_and_two_byte_messages(self):
        self.assertEqual(self.decoder.feed(bytes([0xFA, 0xF8, 0xFC, 0xC1, 5, 0xD0, 12])),
                         [[0xFA], [0xF8], [0xFC], [0xC1, 5], [0xD0, 12]])

    def test_partial_messages_running_status_and_interleaved_clock(self):
        self.assertEqual(self.decoder.feed(bytes([0x90, 60])), [])
        self.assertEqual(self.decoder.feed(bytes([0xF8, 100, 61, 0])),
                         [[0xF8], [0x90, 60, 100], [0x90, 61, 0]])

    def test_sysex_across_chunks_with_realtime(self):
        self.assertEqual(self.decoder.feed(bytes([0xF0, 0x7D, 1])), [])
        self.assertEqual(self.decoder.feed(bytes([0xFA, 2, 0xF7])),
                         [[0xFA], [0xF0, 0x7D, 1, 2, 0xF7]])

    def test_interrupted_and_undefined_messages_recover(self):
        self.assertEqual(self.decoder.feed(bytes([0x90, 60, 0xF4, 4, 0xF6, 0xF9, 0xFC])),
                         [[0xF6], [0xFC]])
        self.assertEqual(self.decoder.feed(bytes([0xF0, 1, 0x90, 3, 4])), [[0x90, 3, 4]])

    def test_overlong_sysex_is_discarded_then_decoder_recovers(self):
        self.assertEqual(self.decoder.feed(bytes([0xF0]) + bytes(65535)), [])
        self.assertEqual(self.decoder.feed(bytes([0xF8, 0xF7, 0xF6])), [[0xF8], [0xF6]])

    def test_midi_to_serial_preserves_message_lengths(self):
        bridge = Serial2Midi(115200, 1, "unused")
        port = Mock()
        for message in ([0xFA], [0xC0, 3], [0x90, 60, 100], [0xF0, 0x7D, 0xF7]):
            bridge.process_serial_output(message, port)
        self.assertEqual([call.args[0] for call in port.write.call_args_list],
                         [bytes([0xFA]), bytes([0xC0, 3]), bytes([0x90, 60, 100]), bytes([0xF0, 0x7D, 0xF7])])

    def test_serial_to_midi_emits_complete_messages(self):
        bridge = Serial2Midi(115200, 1, "unused")
        midi = Mock()
        bridge.process_serial_input(bytes([0x90, 60]), midi)
        midi.send_message.assert_not_called()
        bridge.process_serial_input(bytes([0xF8, 100, 0xFC]), midi)
        self.assertEqual([call.args[0] for call in midi.send_message.call_args_list],
                         [[0xF8], [0x90, 60, 100], [0xFC]])


if __name__ == "__main__":
    unittest.main()
