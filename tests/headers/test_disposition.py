import pytest
from kettu.headers import ContentDisposition
from kettu.response import ResponseHeaders


@pytest.mark.parametrize('filename, header', [
    (None, 'attachment'),
    ('a b;c.txt', 'attachment; filename="a b;c.txt"'),
    ('é.txt', "attachment; filename=\"_.txt\"; filename*=UTF-8''%C3%A9.txt"),
    ('a"b', "attachment; filename=\"a_b\"; filename*=UTF-8''a%22b"),
    ('a\\b', "attachment; filename=\"a_b\"; filename*=UTF-8''a%5Cb"),
    ('5%41', "attachment; filename=\"5_41\"; filename*=UTF-8''5%2541"),
    # From `os.listdir`, for a name that is not in UTF-8.
    ('\udce9.txt', "attachment; filename=\"_.txt\"; filename*=UTF-8''%3F.txt"),
    ('a\r\nb', "attachment; filename=\"a__b\"; filename*=UTF-8''a%0D%0Ab"),
])
def test_disposition_as_header(filename, header):
    disposition = ContentDisposition('attachment', filename)
    assert disposition.as_header() == str(disposition) == header
    header.encode('ascii')


@pytest.mark.parametrize('disposition', ['', 'a b', 'inline; x=y', 'é'])
def test_disposition_invalid(disposition):
    with pytest.raises(ValueError):
        ContentDisposition(disposition).as_header()


def test_disposition_in_a_response():
    headers = ResponseHeaders()
    headers.content_disposition = ContentDisposition('inline', 'a.txt')
    assert headers.content_disposition == 'inline; filename="a.txt"'
    headers.add(ContentDisposition('attachment'))
    assert headers.content_disposition == 'attachment'
    headers.content_disposition = 'attachment; filename=b'
    assert headers.content_disposition == 'attachment; filename=b'
