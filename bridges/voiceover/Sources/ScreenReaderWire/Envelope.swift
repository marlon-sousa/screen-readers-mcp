// ROLE: entity, the request and response frames every session exchanges, and the error a response may carry.
// `cmd` is a raw string, so an unknown command reaches the registry as data instead of failing to decode.
// The Python bridge's error frame carries both keys, `{"id":7,"result":null,"error":{...}}`, so `outcome()`
// reads the error first.

import Foundation

public struct Request: Codable, Equatable, Sendable {
	public var id: Int
	public var cmd: String
	public var params: [String: JSONValue] = [:]

	public init(id: Int, cmd: String, params: [String: JSONValue] = [:]) {
		self.id = id
		self.cmd = cmd
		self.params = params
	}

	public init(from decoder: any Decoder) throws {
		let box = try decoder.container(keyedBy: CodingKeys.self)
		id = try box.decode(Int.self, forKey: .id)
		cmd = try box.decode(String.self, forKey: .cmd)
		params = try box.decode([String: JSONValue].self, forKey: .params, orDefault: params)
	}

	public func params<Value: Decodable>(as type: Value.Type) throws -> Value {
		try JSONValue.object(params).decoded(as: type)
	}
}

public struct ErrorInfo: Codable, Equatable, Sendable {
	public var message: String
	/// nil means an ordinary failure, the only kind there was before codes existed.
	public var code: ErrorCode?
	/// The details of `code`; empty when it has none.
	public var data: [String: String] = [:]

	public init(message: String, code: ErrorCode? = nil, data: [String: String] = [:]) {
		self.message = message
		self.code = code
		self.data = data
	}

	public init(from decoder: any Decoder) throws {
		let box = try decoder.container(keyedBy: CodingKeys.self)
		message = try box.decode(String.self, forKey: .message)
		code = try box.decodeIfPresent(ErrorCode.self, forKey: .code)
		data = try box.decode([String: String].self, forKey: .data, orDefault: data)
	}
}

/// The bridge is still working on a request and answers it within `seconds`; the final frame follows.
public struct Pending: Codable, Equatable, Sendable {
	/// A plain string, so an unknown reason still reads as waiting.
	public var reason: String
	public var seconds: Double

	public init(reason: String, seconds: Double) {
		self.reason = reason
		self.seconds = seconds
	}
}

public struct Response: Codable, Equatable, Sendable {
	public enum Outcome: Equatable, Sendable {
		case success(JSONValue)
		case failure(ErrorInfo)
	}

	public var id: Int
	public var result: JSONValue?
	public var error: ErrorInfo?
	public var pending: Pending?

	public init(id: Int, result: JSONValue? = nil, error: ErrorInfo? = nil, pending: Pending? = nil) {
		self.id = id
		self.result = result
		self.error = error
		self.pending = pending
	}

	public init(from decoder: any Decoder) throws {
		let box = try decoder.container(keyedBy: CodingKeys.self)
		id = try box.decode(Int.self, forKey: .id)
		// A result sent as null is an answer; a frame with no result key carries none.
		result = box.contains(.result) ? try box.decode(JSONValue.self, forKey: .result) : nil
		error = try box.decodeIfPresent(ErrorInfo.self, forKey: .error)
		pending = try box.decodeIfPresent(Pending.self, forKey: .pending)
	}

	public static func succeeded(id: Int, with value: some Encodable) throws -> Response {
		Response(id: id, result: try JSONValue(encoding: value))
	}

	public static func failed(id: Int, message: String) -> Response {
		Response(id: id, error: ErrorInfo(message: message))
	}

	public func outcome() throws -> Outcome {
		if let error {
			return .failure(error)
		}
		guard let result else {
			throw ValidationError(path: "Response.result", reason: "frame carries neither a result nor an error")
		}
		return .success(result)
	}
}
