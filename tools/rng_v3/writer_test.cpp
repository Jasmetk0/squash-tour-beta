// Test-only composition in a disposable copy of the writer package.
#define PyInit__g2_canonical PyInit__original_writer
#include "canonical_writer.cpp"
#undef PyInit__g2_canonical
#define V3_WRITER_TEST
#include "candidate.cpp"

PyMODINIT_FUNC PyInit__g2_canonical() { return v3::install(PyInit__original_writer()); }
