
import sys
sys.path.append("../")

import gi
import configparser
import argparse
from datetime import datetime
import pytz

gi.require_version("Gst", "1.0")
from gi.repository import Gst, GLib
from ctypes import *
import time
import os
import math

from common.is_aarch_64 import is_aarch64
from common.bus_call import bus_call
from common.FPS import PERF_DATA

import cv2
import numpy as np
from pymongo import MongoClient
from bson import ObjectId
import json

IST = pytz.timezone("Asia/Kolkata")
# now_ist = datetime.now(IST)
folder_name = "../data"

class Database:
    def __init__(self, username="bajaj"):  # 👈 pass actual username later
        self.client = MongoClient("mongodb://127.0.0.1:27017/")
        self.user_db = self.client[f"user_{username}_db"]
        self.captured_images = self.user_db["captured_images"]
        print("✅ Connected to user DB:", self.user_db.name)

    def insert_event(self, event_doc: dict):
        try:
            result = self.captured_images.insert_one(event_doc)
            print("✅ Inserted into captured_images:", result.inserted_id)
            return result.inserted_id
        except Exception as e:
            print("❌ MongoDB Insert Error:", e)
            return None

import pyds

# key = (stream_id, roi_id, object_id)
# value = { "entry_time": datetime, "db_id": ObjectId, "image_path": str }
roi_entry_state = {}
# ROI dwell tracking
line_entry_state = {}
# Line crossing debounce
perf_data = None
db = Database()

PGIE_CLASS_ID_VEHICLE = 0
PGIE_CLASS_ID_BICYCLE = 1
PGIE_CLASS_ID_PERSON = 2
PGIE_CLASS_ID_ROADSIGN = 3

MUXER_BATCH_TIMEOUT_USEC = 33000
OSD_PROCESS_MODE = 0
OSD_DISPLAY_TEXT = 1

def pgie_src_pad_buffer_probe(pad, info, u_data):
    gst_buffer = info.get_buffer()
    if not gst_buffer:
        return Gst.PadProbeReturn.OK

    batch_meta = pyds.gst_buffer_get_nvds_batch_meta(hash(gst_buffer))
    l_frame = batch_meta.frame_meta_list

    while l_frame:
        try:
            frame_meta = pyds.NvDsFrameMeta.cast(l_frame.data)
        except StopIteration:
            break

        frame_number = frame_meta.frame_num
        stream_id = frame_meta.pad_index
        frame_saved = False
        img_path = None

        l_obj = frame_meta.obj_meta_list
        while l_obj:
            try:
                obj_meta = pyds.NvDsObjectMeta.cast(l_obj.data)
            except StopIteration:
                break

            object_id = int(obj_meta.object_id)
            class_id = int(obj_meta.class_id)

            l_user_meta = obj_meta.obj_user_meta_list
            while l_user_meta:
                try:
                    user_meta = pyds.NvDsUserMeta.cast(l_user_meta.data)
                except StopIteration:
                    break

                if user_meta.base_meta.meta_type == pyds.nvds_get_user_meta_type("NVIDIA.DSANALYTICSOBJ.USER_META"):
                    user_meta_data = pyds.NvDsAnalyticsObjInfo.cast(user_meta.user_meta_data)

                    # ✅ ROI EVENT — SAVE ONLY FIRST FRAME (STRING ROI SAFE)
                    if user_meta_data.roiStatus:
                        roi_ids = (
                            list(user_meta_data.roiStatus)
                            if isinstance(user_meta_data.roiStatus, (list, tuple))
                            else [user_meta_data.roiStatus]
                        )
                        for roi_name in roi_ids:
                            roi_name = str(roi_name)  # ✅ KEEP STRING (e.g. "RF", "ENTRY")
                            key = (stream_id, roi_name, object_id)

                            # ✅ ONLY FIRST ENTRY SAVED
                            if key not in roi_entry_state:
                                if not frame_saved:
                                    n_frame = pyds.get_nvds_buf_surface(hash(gst_buffer), frame_meta.batch_id)
                                    frame_copy = np.array(n_frame, copy=True)
                                    frame_copy = cv2.cvtColor(frame_copy, cv2.COLOR_RGBA2BGRA)
                                    img_path = (
                                        f"{folder_name}/stream_{stream_id}/"
                                        f"roi_{roi_name}_obj_{object_id}_frame_{frame_number}.jpg"
                                    )
                                    os.makedirs(os.path.dirname(img_path), exist_ok=True)
                                    cv2.imwrite(img_path, frame_copy)
                                    frame_saved = True

                                now_ist = datetime.now(IST)
                                event_doc = {
                                    "event_type": "roi_entry",
                                    "area_name": roi_name,
                                    "object_id": int(object_id),
                                    "class_id": int(class_id),
                                    "stream_id": int(stream_id),
                                    "frame_number": int(frame_number),
                                    "image_path": img_path,
                                    "date": now_ist.strftime("%Y-%m-%d"),
                                    "time": now_ist.strftime("%H:%M:%S"),
                                    "timestamp": now_ist,
                                    "is_verified": False,
                                    "verified_by": None,
                                    "verified_at": None,
                                }
                                db.insert_event(event_doc)
                                roi_entry_state[key] = True  # ✅ BLOCK FUTURE SAVES
                                print("✅ FIRST ROI ENTRY FRAME SAVED:", event_doc)

                    # ✅ LINE CROSSING — STRING SAFE + FIRST FRAME ONLY
                    if user_meta_data.lcStatus:
                        line_ids = (
                            list(user_meta_data.lcStatus)
                            if isinstance(user_meta_data.lcStatus, (list, tuple))
                            else [user_meta_data.lcStatus]
                        )
                        for line_name in line_ids:
                            line_name = str(line_name)  # ✅ KEEP STRING ("Entry", "Exit")
                            key = (stream_id, line_name, object_id)

                            # ✅ ONLY FIRST LINE CROSS EVENT SAVED
                            if key not in line_entry_state:
                                if not frame_saved:
                                    n_frame = pyds.get_nvds_buf_surface(hash(gst_buffer), frame_meta.batch_id)
                                    frame_copy = np.array(n_frame, copy=True)
                                    frame_copy = cv2.cvtColor(frame_copy, cv2.COLOR_RGBA2BGRA)
                                    img_path = (
                                        f"{folder_name}/stream_{stream_id}/"
                                        f"line_{line_name}_obj_{object_id}_frame_{frame_number}.jpg"
                                    )
                                    os.makedirs(os.path.dirname(img_path), exist_ok=True)
                                    cv2.imwrite(img_path, frame_copy)
                                    frame_saved = True

                                now_ist = datetime.now(IST)
                                event_doc = {
                                    "event_type": "line_crossing",
                                    "area_name": line_name,  # ✅ STRING
                                    "object_id": int(object_id),
                                    "class_id": int(class_id),
                                    "stream_id": int(stream_id),
                                    "frame_number": int(frame_number),
                                    "image_path": img_path,
                                    "date": now_ist.strftime("%Y-%m-%d"),
                                    "time": now_ist.strftime("%H:%M:%S"),
                                    "timestamp": now_ist,
                                    "is_verified": False,
                                    "verified_by": None,
                                    "verified_at": None,
                                }
                                db.insert_event(event_doc)
                                line_entry_state[key] = True  # ✅ BLOCK DUPLICATES
                                print("✅ FIRST LINE CROSS EVENT:", event_doc)

                try:
                    l_user_meta = l_user_meta.next
                except StopIteration:
                    break

            try:
                l_obj = l_obj.next
            except StopIteration:
                break

        stream_index = f"stream{stream_id}"
        perf_data.update_fps(stream_index)

        try:
            l_frame = l_frame.next
        except StopIteration:
            break

    return Gst.PadProbeReturn.OK

def cb_newpad(decodebin, decoder_src_pad, data):
    print("In cb_newpad\n")
    caps = decoder_src_pad.get_current_caps()
    gststruct = caps.get_structure(0)
    gstname = gststruct.get_name()
    source_bin = data
    features = caps.get_features(0)

    print("gstname=", gstname)
    if gstname.find("video") != -1:
        print("features=", features)
        if features.contains("memory:NVMM"):
            bin_ghost_pad = source_bin.get_static_pad("src")
            if not bin_ghost_pad.set_target(decoder_src_pad):
                sys.stderr.write("Failed to link decoder src pad to source bin ghost pad\n")
        else:
            sys.stderr.write(" Error: Decodebin did not pick nvidia decoder plugin.\n")

def decodebin_child_added(child_proxy, Object, name, user_data):
    print("Decodebin child added:", name, "\n")
    if name.find("decodebin") != -1:
        Object.connect("child-added", decodebin_child_added, user_data)
    if "source" in name:
        source_element = child_proxy.get_by_name("source")
        if source_element.find_property("drop-on-latency") is not None:
            Object.set_property("drop-on-latency", True)

def create_source_bin(index, uri):
    print("Creating source bin")
    bin_name = "source-bin-%02d" % index
    print(bin_name)
    nbin = Gst.Bin.new(bin_name)
    if not nbin:
        sys.stderr.write(" Unable to create source bin \n")

    uri_decode_bin = Gst.ElementFactory.make("uridecodebin", "uri-decode-bin")
    if not uri_decode_bin:
        sys.stderr.write(" Unable to create uri decode bin \n")
    uri_decode_bin.set_property("uri", uri)
    uri_decode_bin.connect("pad-added", cb_newpad, nbin)
    uri_decode_bin.connect("child-added", decodebin_child_added, nbin)

    Gst.Bin.add(nbin, uri_decode_bin)
    bin_pad = nbin.add_pad(Gst.GhostPad.new_no_target("src", Gst.PadDirection.SRC))
    if not bin_pad:
        sys.stderr.write(" Failed to add ghost pad in source bin \n")
        return None
    return nbin

def make_element(element_name, i):
    element = Gst.ElementFactory.make(element_name, element_name)
    if not element:
        sys.stderr.write(" Unable to create {0}".format(element_name))
    element.set_property("name", "{0}-{1}".format(element_name, str(i)))
    return element

def main(args, requested_pgie=None, config=None, disable_probe=False):
    input_sources = args
    number_sources = len(input_sources)

    global perf_data
    perf_data = PERF_DATA(number_sources)

    Gst.init(None)

    print("Creating Pipeline \n ")
    pipeline = Gst.Pipeline()
    is_live = False

    if not pipeline:
        sys.stderr.write(" Unable to create Pipeline \n")

    print("Creating streamux \n ")
    streammux = Gst.ElementFactory.make("nvstreammux", "Stream-muxer")
    if not streammux:
        sys.stderr.write(" Unable to create NvStreamMux \n")

    pipeline.add(streammux)

    for i in range(number_sources):
        print("Creating source_bin ", i, " \n ")
        uri_name = input_sources[i]
        if uri_name.find("rtsp://") == 0:
            is_live = True
        source_bin = create_source_bin(i, uri_name)
        if not source_bin:
            sys.stderr.write("Unable to create source bin \n")
        pipeline.add(source_bin)
        padname = "sink_%u" % i
        sinkpad = streammux.get_request_pad(padname)
        if not sinkpad:
            sys.stderr.write("Unable to create sink pad bin \n")
        srcpad = source_bin.get_static_pad("src")
        if not srcpad:
            sys.stderr.write("Unable to create src pad bin \n")
        srcpad.link(sinkpad)

    queue1 = Gst.ElementFactory.make("queue", "queue1")
    pipeline.add(queue1)

    print("Creating Pgie \n ")
    pgie = Gst.ElementFactory.make("nvinferserver", "primary-inference")
    if not pgie:
        sys.stderr.write(" Unable to create pgie \n")

    print("Creating nvstreamdemux \n ")
    tracker = Gst.ElementFactory.make("nvtracker", "tracker")
    if not tracker:
        sys.stderr.write(" Unable to create tracker \n")

    print("Creating nvdsanalytics \n ")
    nvanalytics = Gst.ElementFactory.make("nvdsanalytics", "analytics")
    if not nvanalytics:
        sys.stderr.write(" Unable to create nvanalytics \n")
    nvanalytics.set_property("config-file", "./config/config_nvdsanalytics.txt")

    nvvidconv1 = Gst.ElementFactory.make("nvvideoconvert", "convertor1")
    if not nvvidconv1:
        sys.stderr.write(" Unable to create nvvidconv1 \n")

    print("Creating filter1 \n ")
    caps1 = Gst.Caps.from_string("video/x-raw(memory:NVMM), format=RGBA")
    filter1 = Gst.ElementFactory.make("capsfilter", "filter1")
    if not filter1:
        sys.stderr.write(" Unable to get the caps filter1 \n")
    filter1.set_property("caps", caps1)

    nvstreamdemux = Gst.ElementFactory.make("nvstreamdemux", "nvstreamdemux")
    if not nvstreamdemux:
        sys.stderr.write(" Unable to create nvstreamdemux \n")

    if is_live:
        print("Atleast one of the sources is live")
        streammux.set_property("live-source", 1)

    streammux.set_property("width", 1920)
    streammux.set_property("height", 1080)
    streammux.set_property("batch-size", number_sources)
    streammux.set_property("batched-push-timeout", MUXER_BATCH_TIMEOUT_USEC)

    pgie.set_property(
        "config-file-path", "./config/config_triton_primary_python_backend_model.txt"
    )

    pgie_batch_size = pgie.get_property("batch-size")
    if pgie_batch_size != number_sources:
        print(
            "WARNING: Overriding infer-config batch-size",
            pgie_batch_size,
            " with number of sources ",
            number_sources,
            " \n",
        )
        pgie.set_property("batch-size", number_sources)

    config = configparser.ConfigParser()
    config.read("./config/dsnvanalytics_tracker_config.txt")
    config.sections()

    for key in config["tracker"]:
        if key == "tracker-width":
            tracker_width = config.getint("tracker", key)
            tracker.set_property("tracker-width", tracker_width)
        if key == "tracker-height":
            tracker_height = config.getint("tracker", key)
            tracker.set_property("tracker-height", tracker_height)
        if key == "gpu-id":
            tracker_gpu_id = config.getint("tracker", key)
            tracker.set_property("gpu_id", tracker_gpu_id)
        if key == "ll-lib-file":
            tracker_ll_lib_file = config.get("tracker", key)
            tracker.set_property("ll-lib-file", tracker_ll_lib_file)
        if key == "ll-config-file":
            tracker_ll_config_file = config.get("tracker", key)
            tracker.set_property("ll-config-file", tracker_ll_config_file)

    print("Adding elements to Pipeline \n")
    pipeline.add(pgie)
    pipeline.add(tracker)
    pipeline.add(nvanalytics)
    pipeline.add(nvstreamdemux)
    pipeline.add(nvvidconv1)
    pipeline.add(filter1)

    mem_type = int(pyds.NVBUF_MEM_CUDA_UNIFIED)
    streammux.set_property("nvbuf-memory-type", mem_type)
    nvvidconv1.set_property("nvbuf-memory-type", mem_type)

    # linking
    streammux.link(queue1)
    queue1.link(pgie)
    pgie.link(tracker)
    tracker.link(nvanalytics)
    nvanalytics.link(nvvidconv1)
    nvvidconv1.link(filter1)
    filter1.link(nvstreamdemux)

    # creating demux src
    for i in range(number_sources):
        queue = make_element("queue", i)
        pipeline.add(queue)

        nvvideoconvert = make_element("nvvideoconvert", i)
        pipeline.add(nvvideoconvert)

        nvdsosd = make_element("nvdsosd", i)
        pipeline.add(nvdsosd)
        nvdsosd.set_property("process-mode", OSD_PROCESS_MODE)
        nvdsosd.set_property("display-text", OSD_DISPLAY_TEXT)

        padname = "src_%u" % i
        demuxsrcpad = nvstreamdemux.get_request_pad(padname)
        if not demuxsrcpad:
            sys.stderr.write("Unable to create demux src pad \n")

        queuesinkpad = queue.get_static_pad("sink")
        if not queuesinkpad:
            sys.stderr.write("Unable to create queue sink pad \n")
        demuxsrcpad.link(queuesinkpad)

        nvvidconv_postosd = make_element("nvvideoconvert", i + 100)
        caps = make_element("capsfilter", i)
        caps.set_property(
            "caps", Gst.Caps.from_string("video/x-raw(memory:NVMM), format=I420")
        )

        encoder = make_element("nvv4l2h264enc", i)
        print("Creating H264 Encoder")
        if not encoder:
            sys.stderr.write(" Unable to create encoder")
        encoder.set_property("bitrate", 4000000)
        encoder.set_property("tuning-info-id", 1)

        rtspclientsink = make_element("rtspclientsink", i)
        if not rtspclientsink:
            sys.stderr.write(" Unable to create rtspclientsink \n")
        rtspclientsink.set_property("location", f"rtsp://127.0.0.1:8554/stream{i}")
        rtspclientsink.set_property("protocols", "tcp")

        pipeline.add(nvvidconv_postosd)
        pipeline.add(caps)
        pipeline.add(encoder)
        pipeline.add(rtspclientsink)

        queue.link(nvvideoconvert)
        nvvideoconvert.link(nvdsosd)
        nvdsosd.link(nvvidconv_postosd)
        nvvidconv_postosd.link(caps)
        caps.link(encoder)
        encoder.link(rtspclientsink)

    print("Linking elements in the Pipeline \n")

    loop = GLib.MainLoop()
    bus = pipeline.get_bus()
    bus.add_signal_watch()
    bus.connect("message", bus_call, loop)

    pgie_src_pad = filter1.get_static_pad("sink")
    if not pgie_src_pad:
        sys.stderr.write(" Unable to get src pad \n")
    else:
        pgie_src_pad.add_probe(Gst.PadProbeType.BUFFER, pgie_src_pad_buffer_probe, 0)

    GLib.timeout_add(5000, perf_data.perf_print_callback)

    print("Now playing...")
    for i, source in enumerate(input_sources):
        print(i, ": ", source)

    print("Starting pipeline \n")
    pipeline.set_state(Gst.State.PLAYING)
    try:
        loop.run()
    except:
        pass

    print("Exiting app\n")
    pipeline.set_state(Gst.State.NULL)

def parse_args():
    parser = argparse.ArgumentParser(
        prog="deepstream_demux_multi_in_multi_out.py",
        description=(
            "deepstream-demux-multi-in-multi-out takes multiple URI streams as input"
            " and uses nvstreamdemux to split batches and output separate buffer/streams"
        ),
    )
    parser.add_argument(
        "-i",
        "--input",
        help="Path to input streams",
        nargs="+",
        metavar="URIs",
        default=["a"],
        required=True,
    )
    args = parser.parse_args()
    stream_paths = args.input
    return stream_paths

if __name__ == "__main__":
    stream_paths = parse_args()
    sys.exit(main(stream_paths))

