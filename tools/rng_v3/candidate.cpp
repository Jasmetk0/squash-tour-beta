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

PyMODINIT_FUNC PyInit__rng_v3() {
    PyObject* module = PyModule_Create(&v3::module);
    if (!module) return nullptr;
    const bool ready = gen2_rng::prepare_type() && v3::prepare();
    if (ready && v3::register_api(module) && sport_math::install(module)) return module;
    Py_DECREF(module);
    return nullptr;
}
