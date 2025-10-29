#!/usr/bin/env python
import sys
import argparse
import xmltodict

__author__ = "Richard Buknicz"
__copyright__ = "Copyright 2025, Routingalchemy RFC Tree Project"
__license__ = "GPL"
__version__ = "0.2"
__maintainer__ = "Richard Buknicz"
__status__ = "Development"


class rfc_tree:

    def __init__(self, xml_file):

        self.rfc_index = {}
        self.rfc_dict = {}
        self.index_open(xml_file)
        self.id_indexer()

    def index_open(self, xml_file):
        """XML file opener"""
        try:
            with open(xml_file, "r", encoding="utf-8") as file:
                self.rfc_dict = (xmltodict.parse(file.read()))["rfc-index"]["rfc-entry"]
        except FileNotFoundError:
            sys.exit(f"File not found {xml_file}")
        except xmltodict.expat.ExpatError as e:
            sys.exit(f"XML parsing error: {e}")
        except Exception as e:
            sys.exit(f"Unexpected error: {e}")

    def id_indexer(self): # thinking about its usefulness
        """creates an index on the RFC number and the position in the list to minimise search"""
        for id_index, rfc_entry in enumerate(self.rfc_dict):
            self.rfc_index.update({rfc_entry["doc-id"]: id_index})

    def collect_rfc_data(self, rfc_no):
        """collect necesary rfc data"""
        try:
            rfc_i_id = self.rfc_index[rfc_no]
        except KeyError:
            sys.exit(f"RFC {rfc_no} not found or incorrect format")
        return {
            # "id": self.rfc_dict[rfc_i_id]["doc-id"],
            "title": self.rfc_dict[rfc_i_id]["title"],
            # "obs": self.rfc_dict[rfc_i_id]["obsoletes"]["doc-id"] if self.rfc_dict[rfc_i_id].get("obsoletes", None) is not None else "",
            "obs-by": (
                self.rfc_dict[rfc_i_id]["obsoleted-by"]["doc-id"]
                if self.rfc_dict[rfc_i_id].get("obsoleted-by", None) is not None
                else ""
            ),
            # "upd": self.rfc_dict[rfc_i_id]["updates"]["doc-id"] if self.rfc_dict[rfc_i_id].get("updates", None) is not None else "",
            "upd-by": (
                self.rfc_dict[rfc_i_id]["updated-by"]["doc-id"]
                if self.rfc_dict[rfc_i_id].get("updated-by", None) is not None
                else ""
            ),
        }

    def rfc_atrib_walk(self, rfc_no, visited=None):
        if visited is None:
            visited = set()
        if rfc_no in visited:
            return []
        visited.add(rfc_no)
        rfc_data = self.collect_rfc_data(rfc_no)
        changes = []
        upd_by = rfc_data["upd-by"]
        obs_by = rfc_data["obs-by"]
        print(
            f"RFC: {rfc_no}{', Updated-by: ' if upd_by != '' else ''}{upd_by}{', Obsoleted-by: ' if obs_by != '' else ''}{obs_by}"
        )
        if isinstance(obs_by, list):
                for obs_rfc in obs_by:
                    self.rfc_update_append(visited, changes, obs_rfc, "obs-by")
        elif obs_by:
            self.rfc_update_append(visited, changes, obs_by, "obs-by")
        # If no obsoleted-by, check updated-by 
        elif upd_by:
            if isinstance(upd_by, list) and upd_by:
                for upd_rfc in upd_by:
                    self.rfc_update_append(visited, changes, upd_rfc, "upd-by")
            else :
                self.rfc_update_append(visited, changes, upd_by, "upd-by")
        return changes

    def rfc_update_append(self, visited, changes, chg_attrib, chg_type):
        return changes.append(
            {
                "rfc": chg_attrib,
                "data": self.collect_rfc_data(chg_attrib),
                "chg_type": chg_type,
                "changes": self.rfc_atrib_walk(chg_attrib, visited),
            }
        )

    def rfc_tree_to_dot(self, tree, rfc_no):
        lines = ["digraph RFC_tree {", "rankdir=BT;"]

        def add_edges(node, parent=None, chg_type=None):
            if isinstance(node, list):
                for child in node:
                    add_edges(child, parent, chg_type)
            elif isinstance(node, dict):
                current = node["rfc"]
                label = node["data"]["title"].replace("'", '"')
                lines.append(
                    f'"{current}" [label="{current}\\n{label}", style=filled, fillcolor=white];'
                )
                if parent:
                    # Edge color and style based on relationship
                    if node.get("chg_type") == "upd-by":
                        lines.append(
                            f'"{parent}" -> "{current}" [color=blue, label="Updated-by"];'
                        )
                    elif node.get("chg_type") == "obs-by":
                        lines.append(
                            f'"{parent}" -> "{current}" [color=red, style=dashed, label="Obsoleted-by"];'
                        )
                    else:
                        lines.append(f'"{parent}" -> "{current}";')
                for child in node.get("changes", []):
                    add_edges(child, current, node.get("chg_type"))

        add_edges(tree, None)
        lines.append("}")
        return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser(
        description="Script to read the RFC-Index XML File and map out an RFC's relations"
    )
    parser.add_argument(
        "-s",
        "--search",
        help="RFC to search in RFCXXXX format. (eg.: RFC0040,RFC0791,RFC5544)",
        required=True,
        metavar="search",
    )
    parser.add_argument(
        "-i",
        "--input_file",
        help="XML input file",
        required=False,
        default="rfc-index.xml",
        metavar="input_file",
    )
    parser.add_argument(
        "-o",
        "--output_type",
        help="dot or png output",
        required=False,
        default="dot",
        metavar="output_type",
    )
    args = parser.parse_args()

    rfc_map = rfc_tree(args.input_file)

    rfc_no = args.search
    rfc_tree_data = {
        "rfc": rfc_no,
        "data": rfc_map.collect_rfc_data(rfc_no),
        "changes": rfc_map.rfc_atrib_walk(rfc_no),
    }

    dot_output = rfc_map.rfc_tree_to_dot(rfc_tree_data, rfc_no)
    match args.output_type:
        case "dot":
            try:
                with open(f"{rfc_no}_rfc_tree.dot", "w", encoding="utf-8") as f:
                    f.write(dot_output)
                    print(f"Graphwiz file generated: {rfc_no}_rfc_tree.dot")
            except PermissionError:
                sys.exit("Permission denied to write the file")
            except Exception as e:
                sys.exit(f"Unexpected error: {e}")

        case "png":
            try:
                import graphviz

                graph = graphviz.Source(dot_output)
                graph.format = "png"
                graph.render(filename=f"{rfc_no}_rfc_tree", cleanup=True)
                print(f"{rfc_no}_rfc_tree.png diagram generated: ")
            except ImportError:
                sys.exit(
                    "graphviz package not installed. Install with: pip install graphviz"
                )
            except Exception as e:
                sys.exit(f"Unexpected error: {e}")
        case _:
            sys.exit(
                f"Incorrect Output type: {args.output_type}. Choose between dot or png"
            )


if __name__ == "__main__":
    main()
