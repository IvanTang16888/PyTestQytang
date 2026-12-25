"""PART4 第4天任务1：gNMI SAMPLE 双路径订阅 C9800-2 的 OSPF 邻居与路由表，只在快照变化时打印事件。"""
import os
from datetime import datetime
from ipaddress import IPv4Address
from pathlib import Path
from threading import Event

import grpc
from pygnmi.client import telemetryParser
from pygnmi.create_gnmi_path import gnmi_path_generator
from pygnmi.spec.v080 import gnmi_pb2
from pygnmi.spec.v080.gnmi_pb2_grpc import gNMIStub

TARGET = "192.168.98.2:9339"
CA_CERT = "/QYT_NGINX/cfssl/ca.cer"
NBR_PATH = "rfc7951:/Cisco-IOS-XE-ospf-oper:ospf-oper-data"
RIB_PATH = ("rfc7951:/ietf-routing:routing-state/routing-instance[name=default]"
            "/ribs/rib[name=ipv4-default]/routes")
WATCH_PREFIXES = {"10.1.1.0/24", "10.1.2.0/24"}
SAMPLE_NS = 3 * 1_000_000_000


def parse_neighbors(val):
    neighbors = {}
    for inst in val.get("ospfv2-instance", []):
        for area in inst.get("ospfv2-area", []):
            for intf in area.get("ospfv2-interface", []):
                for nbr in intf.get("ospfv2-neighbor", []):
                    neighbors[str(IPv4Address(int(nbr["nbr-id"])))] = nbr["state"]
    return neighbors


def parse_routes(val):
    routes = {}
    for route in val.get("route", []):
        prefix = route["destination-prefix"]
        if "ospf" in route.get("source-protocol", "") and prefix in WATCH_PREFIXES:
            routes[prefix] = route.get("next-hop", {}).get("next-hop-address", "")
    return routes


def classify(kind, prev, curr):
    if prev is None:
        return "INIT"
    if kind == "NEIGHBOR":
        return "DOWN" if not curr else "CHANGE"
    if not curr:
        return "WITHDRAWN"
    return "ADDED" if set(curr) - set(prev) else "CHANGE"


def detail(kind, curr):
    if not curr:
        return "(无 OSPF 邻居)" if kind == "NEIGHBOR" else "(目标前缀全部撤回)"
    if kind == "NEIGHBOR":
        return ", ".join(f"{rid}={state}" for rid, state in sorted(curr.items()))
    return ", ".join(f"{p} via {nh}" for p, nh in sorted(curr.items()))


def print_event(kind, event, curr):
    print(f"{datetime.now():%H:%M:%S}       {kind:<15}{event:<14}{detail(kind, curr)}", flush=True)


def build_request():
    subs = [gnmi_pb2.Subscription(path=gnmi_path_generator(p), mode=gnmi_pb2.SAMPLE,
                                  sample_interval=SAMPLE_NS) for p in (NBR_PATH, RIB_PATH)]
    return gnmi_pb2.SubscribeRequest(subscribe=gnmi_pb2.SubscriptionList(
        subscription=subs, mode=gnmi_pb2.SubscriptionList.STREAM, encoding=gnmi_pb2.JSON_IETF))


def request_stream(request, stopped):
    yield request
    stopped.wait()


def main():
    auth = (("username", os.environ.get("NET_DEVICE_USER", "admin")),
            ("password", os.environ["NET_DEVICE_PASSWORD"]))
    credentials = grpc.ssl_channel_credentials(root_certificates=Path(CA_CERT).read_bytes())
    parsers = {"ospf-oper-data": ("NEIGHBOR", parse_neighbors), "routes": ("ROUTE", parse_routes)}
    last = {"NEIGHBOR": None, "ROUTE": None}
    stopped = Event()
    print(f"{'Time':<15}{'Type':<15}{'Event':<14}Detail")
    with grpc.secure_channel(TARGET, credentials) as channel:
        stream = gNMIStub(channel).Subscribe(request_stream(build_request(), stopped), metadata=auth)
        try:
            for message in stream:
                for upd in telemetryParser(message).get("update", {}).get("update", []):
                    kind, parse = next(v for k, v in parsers.items() if upd["path"].endswith(k))
                    curr = parse(upd["val"])
                    if curr != last[kind]:
                        print_event(kind, classify(kind, last[kind], curr), curr)
                        last[kind] = curr
        except KeyboardInterrupt:
            print("\n订阅结束（Ctrl+C）")
        finally:
            stream.cancel()
            stopped.set()


if __name__ == "__main__":
    main()
