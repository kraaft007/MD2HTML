.PHONY: test

test:
	python3 -B -m unittest discover -s tests -v

.PHONY: test-preview
test-preview:
	MD2PRINT_GUI_TEST=1 python3 -B tests/test_preview.py
