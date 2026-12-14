import copy
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from drama import asset_info, generate_asset, validate
from episodes import create, episodes, ROOT, save_board


class StudioTests(unittest.TestCase):
    def setUp(self):
        self.board = validate(json.loads((ROOT/'末班车/01/board.json').read_text(encoding='utf-8')))

    def test_shared_board_and_discovery(self):
        with TemporaryDirectory() as d:
            root = Path(d)
            work = create('末班车','01',root)
            save_board(work/'board.json',self.board)
            self.assertEqual(episodes(root),[work])
            self.assertEqual(json.loads((work/'board.json').read_text(encoding='utf-8')),self.board)
            with self.assertRaises(ValueError): create('../other','02',root)
            with self.assertRaises(FileExistsError): create('末班车','01',root)

    def test_edit_line_changes_only_one_audio(self):
        with TemporaryDirectory() as d:
            folder = Path(d)
            updated = copy.deepcopy(self.board)
            updated['shots'][2]['line'] += '再等一会。'
            changes = [(i,k) for i,(a,b) in enumerate(zip(self.board['shots'],updated['shots'])) for k in ('audio','image') if asset_info(folder,self.board,a,k)[1] != asset_info(folder,updated,b,k)[1]]
            self.assertEqual(changes,[(2,'audio')])
            with patch('drama.key',return_value='test'), patch('drama.post',return_value=b'test wav') as post:
                for _ in range(2): generate_asset(folder,updated,updated['shots'][2],'audio')
                post.assert_called_once()
                generate_asset(folder,updated,updated['shots'][2],'audio',force=True)
                self.assertEqual(post.call_count,2)

if __name__ == '__main__': unittest.main()
