FPS = 24
SHOTS = {"bench":4, "features":4, "package":5, "bonds":2, "die":4, "control":3,
         "array":4, "write":3, "memory":3, "tail":6, "result":6}
DETAILS = {"c_ready":4, "p_valid":3, "m_ready":4, "stripes":4, "buffers":4, "c_rsp":3}
INSTRUMENTS = {"readout":4, "fc2view":4, "chainview":5}
SCREENS = ("bench", "features", "tail", "result", *INSTRUMENTS)
TAKES = SHOTS | DETAILS | INSTRUMENTS
PROGRAM = ("bench","features","package","bonds","die","control","c_ready","p_valid","m_ready",
           "stripes","buffers","array","write","memory","c_rsp","readout","fc2view","tail","result")
