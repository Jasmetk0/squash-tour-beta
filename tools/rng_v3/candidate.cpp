// Standalone vectors, numerical trials and paired benchmarks only.
#include "match_rng_v3.hpp"
#include "math_fast.hpp"

namespace v3 {
static PyObject* legacy(PyObject*, PyObject* seed) {
    if (Py_TYPE(seed) != seed_type) {
        PyErr_SetString(PyExc_TypeError, "expected Seed");
        return nullptr;
    }
    return base::match_rng(nullptr, seed);
}

static PyMethodDef factories[] = {
    {"make", factory, METH_O, nullptr},
    {"legacy", legacy, METH_O, nullptr},
    {nullptr, nullptr, 0, nullptr}};
static PyModuleDef module = {PyModuleDef_HEAD_INIT, "_rng_v3", nullptr, -1, factories};

}  // namespace v3

static bool initialize(PyObject* module) {
    if (!gen2_rng::prepare_type()) return false;
    if (!v3::prepare()) return false;
    if (!v3::register_api(module)) return false;
    return sport_math::install(module);
}

PyMODINIT_FUNC PyInit__rng_v3() {
    PyObject* module = PyModule_Create(&v3::module);
    if (!module) return nullptr;
    if (initialize(module)) return module;
    Py_DECREF(module);
    return nullptr;
}
